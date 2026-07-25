import os
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
from typing import List, Dict, Any, Optional, Tuple
from app.config import settings
from app.ui.theme import AppTheme
from app.audio.recorder import AudioRecorder

class SettingsPanel(ctk.CTkFrame):
    """Configuration panel to manage API tokens, models, theme preferences, directories, and audio inputs."""
    
    def __init__(self, parent: Any, on_settings_changed_callback: Optional[Any] = None):
        super().__init__(parent, fg_color="transparent")
        
        self.on_settings_changed_callback = on_settings_changed_callback
        
        # Audio device caches
        self.mics_list: List[Dict[str, Any]] = []
        self.sys_list: List[Dict[str, Any]] = []
        self.mic_names_to_ids: Dict[str, int] = {}
        self.sys_names_to_ids: Dict[str, int] = {}
        
        # Layout Config
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        # Scroll container for settings forms
        self.scroll = ctk.CTkScrollableFrame(self, fg_color=AppTheme.COLOR_CARD, border_color=AppTheme.COLOR_BORDER, border_width=1)
        self.scroll.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        self.scroll.grid_columnconfigure(0, weight=1)
        
        self._build_settings_form()
        self.load_values_from_env()

    def _build_settings_form(self):
        """Builds labels, input boxes, directories pickers, and device selectors."""
        # 1. Title
        lbl_title = ctk.CTkLabel(self.scroll, text="Application Settings", font=AppTheme.FONT_TITLE, text_color=AppTheme.COLOR_TEXT)
        lbl_title.pack(anchor="w", padx=20, pady=(20, 15))
        
        # 2. Section: API Authentication Keys
        self._create_header("API Authentication Keys")
        
        # OpenAI Key
        self.ent_openai_key, self.btn_toggle_openai = self._create_key_entry("OpenAI API Key:", "OPENAI_API_KEY")
        
        # Hugging Face Token
        self.ent_hf_token, self.btn_toggle_hf = self._create_key_entry("Hugging Face API Token:", "HF_TOKEN")
        
        # 3. Section: Speech & Language Models
        self._create_header("Model Preferences")
        
        # Whisper model size
        self.opt_whisper = self._create_option_row(
            "Whisper Model Size:", 
            ["tiny", "base", "small", "medium", "large-v3"],
            "base"
        )
        
        # 4. Section: Audio Source Configuration
        self._create_header("Audio Source Routing")
        
        # Fetch device lists
        self.mics_list, self.sys_list = AudioRecorder.get_devices()
        self.mic_names_to_ids = {m["name"]: m["id"] for m in self.mics_list}
        self.sys_names_to_ids = {s["name"]: s["id"] for s in self.sys_list}
        
        # Add selectors
        mic_options = list(self.mic_names_to_ids.keys()) if self.mic_names_to_ids else ["No Microphones Found"]
        sys_options = list(self.sys_names_to_ids.keys()) if self.sys_names_to_ids else ["No System Loopbacks Found"]
        
        self.opt_mic = self._create_option_row("Active Microphone Input:", mic_options, mic_options[0])
        self.opt_sys = self._create_option_row("Active Desktop Audio Output (Loopback):", sys_options, sys_options[0])
        
        # Button to refresh device list
        btn_refresh = ctk.CTkButton(
            self.scroll, text="🔄 Refresh Audio Devices", font=AppTheme.FONT_BODY_BOLD,
            fg_color=AppTheme.COLOR_CARD_DARK, hover_color=AppTheme.COLOR_BORDER,
            command=self.refresh_audio_devices, width=200
        )
        btn_refresh.pack(anchor="w", padx=20, pady=(5, 10))

        # 5. Section: Directories & File Paths
        self._create_header("File Management & Paths")
        
        dir_frame = ctk.CTkFrame(self.scroll, fg_color="transparent")
        dir_frame.pack(fill="x", padx=20, pady=5)
        
        lbl_dir = ctk.CTkLabel(dir_frame, text="Meeting Save Location:", font=AppTheme.FONT_BODY_BOLD)
        lbl_dir.pack(side="left")
        
        self.lbl_save_path = ctk.CTkLabel(dir_frame, text=settings.MEETINGS_DIR, font=AppTheme.FONT_BODY, text_color=AppTheme.COLOR_TEXT_MUTED)
        self.lbl_save_path.pack(side="left", padx=10)
        
        btn_browse = ctk.CTkButton(
            dir_frame, text="Browse Folder", font=AppTheme.FONT_SMALL,
            fg_color=AppTheme.COLOR_CARD_DARK, hover_color=AppTheme.COLOR_BORDER,
            command=self.browse_save_directory, width=100
        )
        btn_browse.pack(side="right")
        
        # 6. Section: Appearance Styling
        self._create_header("UI Customization")
        
        self.opt_theme = self._create_option_row("Appearance Theme:", ["dark", "light"], settings.THEME)
        self.opt_accent = self._create_option_row("Accent Highlight Color:", ["blue", "green", "dark-blue"], settings.ACCENT_COLOR)

        # Space
        ctk.CTkLabel(self.scroll, text="").pack(pady=10)
        
        # 7. Action Save Buttons
        btn_save = ctk.CTkButton(
            self.scroll, text="Apply & Save Settings", font=("Segoe UI", 14, "bold"),
            fg_color=AppTheme.COLOR_SUCCESS, hover_color=("#059669", "#047857"),
            command=self.save_settings_to_env, height=40
        )
        btn_save.pack(anchor="w", padx=20, pady=(0, 30))

    def _create_header(self, text: str):
        """Helper to create subheaders."""
        lbl = ctk.CTkLabel(self.scroll, text=text, font=AppTheme.FONT_SUBTITLE, text_color=AppTheme.COLOR_ACCENT)
        lbl.pack(anchor="w", padx=20, pady=(15, 5))

    def _create_key_entry(self, label_text: str, key_name: str) -> Tuple[ctk.CTkEntry, ctk.CTkButton]:
        """Helper to build credential fields with password toggle mask."""
        frame = ctk.CTkFrame(self.scroll, fg_color="transparent")
        frame.pack(fill="x", padx=20, pady=5)
        
        lbl = ctk.CTkLabel(frame, text=label_text, font=AppTheme.FONT_BODY_BOLD, width=150, anchor="w")
        lbl.pack(side="left")
        
        entry = ctk.CTkEntry(frame, show="*", font=AppTheme.FONT_BODY)
        entry.pack(side="left", fill="x", expand=True, padx=5)
        
        # Toggle show/hide button
        btn_toggle = ctk.CTkButton(
            frame, text="👁", font=AppTheme.FONT_SMALL, width=30,
            fg_color=AppTheme.COLOR_CARD_DARK, hover_color=AppTheme.COLOR_BORDER,
            command=lambda: self._toggle_password_visibility(entry)
        )
        btn_toggle.pack(side="right")
        
        return entry, btn_toggle

    def _toggle_password_visibility(self, entry: ctk.CTkEntry):
        """Toggles characters masking between * and empty string."""
        if entry.cget("show") == "*":
            entry.configure(show="")
        else:
            entry.configure(show="*")

    def _create_option_row(self, label_text: str, options: List[str], default_val: str) -> ctk.CTkOptionMenu:
        """Helper to layout dropdown selector rows."""
        frame = ctk.CTkFrame(self.scroll, fg_color="transparent")
        frame.pack(fill="x", padx=20, pady=5)
        
        lbl = ctk.CTkLabel(frame, text=label_text, font=AppTheme.FONT_BODY_BOLD, width=220, anchor="w")
        lbl.pack(side="left")
        
        option_menu = ctk.CTkOptionMenu(frame, values=options, font=AppTheme.FONT_BODY)
        option_menu.set(default_val)
        option_menu.pack(side="right", fill="x", expand=True, padx=(10, 0))
        
        return option_menu

    def refresh_audio_devices(self):
        """Queries hardware components dynamically and updates OptionMenus values."""
        self.mics_list, self.sys_list = AudioRecorder.get_devices()
        self.mic_names_to_ids = {m["name"]: m["id"] for m in self.mics_list}
        self.sys_names_to_ids = {s["name"]: s["id"] for s in self.sys_list}
        
        mic_options = list(self.mic_names_to_ids.keys()) if self.mic_names_to_ids else ["No Microphones Found"]
        sys_options = list(self.sys_names_to_ids.keys()) if self.sys_names_to_ids else ["No System Loopbacks Found"]
        
        self.opt_mic.configure(values=mic_options)
        self.opt_mic.set(mic_options[0])
        
        self.opt_sys.configure(values=sys_options)
        self.opt_sys.set(sys_options[0])
        
        logger.info("Audio device list refreshed.")

    def browse_save_directory(self):
        """Invokes folder picker dialog and sets target string."""
        chosen = filedialog.askdirectory(initialdir=self.lbl_save_path.cget("text"))
        if chosen:
            self.lbl_save_path.configure(text=chosen)

    def load_values_from_env(self):
        """Reads variables from system config settings and displays them in fields."""
        # API Keys
        self.ent_openai_key.delete(0, tk.END)
        self.ent_openai_key.insert(0, settings.OPENAI_API_KEY)
        
        self.ent_hf_token.delete(0, tk.END)
        self.ent_hf_token.insert(0, settings.HF_TOKEN)
        
        # Whisper size
        self.opt_whisper.set(settings.WHISPER_MODEL_SIZE)
        
        # UI prefs
        self.opt_theme.set(settings.THEME)
        self.opt_accent.set(settings.ACCENT_COLOR)
        
        # Paths
        self.lbl_save_path.configure(text=settings.MEETINGS_DIR)

    def get_selected_devices_ids(self) -> Tuple[Optional[int], Optional[int]]:
        """Maps selected names back to integer hardware indexes."""
        mic_name = self.opt_mic.get()
        sys_name = self.opt_sys.get()
        
        mic_id = self.mic_names_to_ids.get(mic_name)
        sys_id = self.sys_names_to_ids.get(sys_name)
        
        return mic_id, sys_id

    def save_settings_to_env(self):
        """Writes current form entries into workspace .env file, reloads config, and alerts user."""
        openai_val = self.ent_openai_key.get().strip()
        hf_val = self.ent_hf_token.get().strip()
        whisper_val = self.opt_whisper.get()
        theme_val = self.opt_theme.get()
        accent_val = self.opt_accent.get()
        save_path_val = self.lbl_save_path.cget("text")
        
        # Load current .env lines or create empty
        env_file_path = os.path.join(settings.WORKSPACE_ROOT, ".env")
        lines = []
        if os.path.exists(env_file_path):
            with open(env_file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
                
        # Parse existing settings
        settings_dict = {}
        for line in lines:
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                settings_dict[k.strip()] = v.strip()
                
        # Update settings dict
        settings_dict["OPENAI_API_KEY"] = openai_val
        settings_dict["HF_TOKEN"] = hf_val
        settings_dict["WHISPER_MODEL_SIZE"] = whisper_val
        settings_dict["SAVE_DIR"] = save_path_val
        settings_dict["THEME"] = theme_val
        settings_dict["ACCENT_COLOR"] = accent_val
        
        # Write back to .env file
        try:
            with open(env_file_path, "w", encoding="utf-8") as f:
                f.write("# AI Meeting Assistant Configurations (Auto-Generated)\n\n")
                for k, v in settings_dict.items():
                    f.write(f"{k}={v}\n")
                    
            logger.info("Settings written back to .env at: %s", env_file_path)
            
            # Update settings object in-memory
            settings.OPENAI_API_KEY = openai_val
            settings.HF_TOKEN = hf_val
            settings.WHISPER_MODEL_SIZE = whisper_val
            settings.MEETINGS_DIR = save_path_val
            settings.THEME = theme_val
            settings.ACCENT_COLOR = accent_val
            
            # Recreate vital directories if path changed
            os.makedirs(settings.MEETINGS_DIR, exist_ok=True)
            settings.DB_PATH = os.path.join(settings.MEETINGS_DIR, "meetings.db")
            
            messagebox.showinfo("Settings Applied", "Configuration saved successfully. Some options (like Whisper models and UI styling theme) might require restarting the app to take full effect.")
            
            if self.on_settings_changed_callback:
                self.on_settings_changed_callback()
                
        except Exception as e:
            logger.error("Failed to write .env configuration: %s", e)
            messagebox.showerror("Error Saving Settings", f"Failed to save settings: {e}")
