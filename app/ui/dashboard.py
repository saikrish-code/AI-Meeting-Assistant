import tkinter as tk
import customtkinter as ctk
from typing import List, Dict, Any, Optional, Callable
from app.ui.theme import AppTheme

class DashboardPanel(ctk.CTkFrame):
    """The central cockpit of the assistant. Hosts recording actions, timer, live transcripts, and live summary boxes."""
    
    def __init__(self, parent: Any, start_callback: Callable[[], None], 
                 stop_callback: Callable[[], None], pause_callback: Callable[[], None]):
        super().__init__(parent, fg_color="transparent")
        
        self.start_callback = start_callback
        self.stop_callback = stop_callback
        self.pause_callback = pause_callback
        
        # Grid Configuration (2 Columns: Left = Control/Transcript, Right = Summaries/Speakers)
        self.grid_columnconfigure(0, weight=3, minsize=450)
        self.grid_columnconfigure(1, weight=2, minsize=300)
        self.grid_rowconfigure(0, weight=1)
        
        # Build panels
        self._build_left_column()
        self._build_right_column()
        
        # Set initial UI states
        self.set_recording_state(is_recording=False, is_paused=False)

    def _build_left_column(self):
        """Constructs the recording controls and real-time transcript log panel."""
        left_frame = ctk.CTkFrame(self, fg_color="transparent")
        left_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10), pady=0)
        left_frame.grid_rowconfigure(0, weight=0) # Controls
        left_frame.grid_rowconfigure(1, weight=2) # Transcript
        left_frame.grid_rowconfigure(2, weight=1) # Actions
        left_frame.grid_columnconfigure(0, weight=1)
        
        # 1. Recording Controls Panel
        ctrl_card = ctk.CTkFrame(left_frame, fg_color=AppTheme.COLOR_CARD, border_color=AppTheme.COLOR_BORDER, border_width=1)
        ctrl_card.grid(row=0, column=0, sticky="ew", padx=0, pady=(0, 10))
        
        # Timer display
        self.timer_label = ctk.CTkLabel(ctrl_card, text="00:00:00", font=("Segoe UI", 36, "bold"), text_color=AppTheme.COLOR_TEXT)
        self.timer_label.pack(side="left", padx=20, pady=15)
        
        # Action Buttons
        btn_frame = ctk.CTkFrame(ctrl_card, fg_color="transparent")
        btn_frame.pack(side="left", fill="both", expand=True, padx=10, pady=15)
        
        self.btn_start = ctk.CTkButton(
            btn_frame, text="Start Meeting", font=AppTheme.FONT_BODY_BOLD,
            fg_color=AppTheme.COLOR_SUCCESS, hover_color=("#059669", "#047857"),
            command=self.start_callback, height=35
        )
        self.btn_start.pack(side="left", padx=5)
        
        self.btn_pause = ctk.CTkButton(
            btn_frame, text="Pause", font=AppTheme.FONT_BODY_BOLD,
            fg_color=AppTheme.COLOR_WARNING, hover_color=("#D97706", "#B45309"),
            command=self.pause_callback, height=35, width=80
        )
        self.btn_pause.pack(side="left", padx=5)
        
        self.btn_stop = ctk.CTkButton(
            btn_frame, text="Stop Meeting", font=AppTheme.FONT_BODY_BOLD,
            fg_color=AppTheme.COLOR_DANGER, hover_color=("#DC2626", "#B91C1C"),
            command=self.stop_callback, height=35
        )
        self.btn_stop.pack(side="left", padx=5)
        
        # Audio status indicators
        status_frame = ctk.CTkFrame(ctrl_card, fg_color="transparent")
        status_frame.pack(side="right", padx=20, pady=15)
        
        self.mic_status = ctk.CTkLabel(status_frame, text="● Mic Active", text_color=AppTheme.COLOR_SUCCESS, font=AppTheme.FONT_SMALL)
        self.mic_status.pack(anchor="w")
        self.sys_status = ctk.CTkLabel(status_frame, text="● System Audio Active", text_color=AppTheme.COLOR_SUCCESS, font=AppTheme.FONT_SMALL)
        self.sys_status.pack(anchor="w")

        # 2. Live Transcript Panel
        transcript_card = ctk.CTkFrame(left_frame, fg_color=AppTheme.COLOR_CARD, border_color=AppTheme.COLOR_BORDER, border_width=1)
        transcript_card.grid(row=1, column=0, sticky="nsew", padx=0, pady=(0, 10))
        transcript_card.grid_rowconfigure(0, weight=0)
        transcript_card.grid_rowconfigure(1, weight=1)
        transcript_card.grid_columnconfigure(0, weight=1)
        
        lbl_transcript = ctk.CTkLabel(transcript_card, text="Live Transcription Log", font=AppTheme.FONT_HEADER, text_color=AppTheme.COLOR_TEXT)
        lbl_transcript.grid(row=0, column=0, sticky="w", padx=15, pady=(10, 5))
        
        # TextBox for scrolling transcript
        self.txt_transcript = ctk.CTkTextbox(transcript_card, font=AppTheme.FONT_BODY, wrap="word", border_width=0)
        self.txt_transcript.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))
        self.txt_transcript.configure(state="disabled")

        # 3. Quick Table Panel for Live Action Items
        actions_card = ctk.CTkFrame(left_frame, fg_color=AppTheme.COLOR_CARD, border_color=AppTheme.COLOR_BORDER, border_width=1)
        actions_card.grid(row=2, column=0, sticky="nsew", padx=0, pady=0)
        actions_card.grid_rowconfigure(0, weight=0)
        actions_card.grid_rowconfigure(1, weight=1)
        actions_card.grid_columnconfigure(0, weight=1)
        
        lbl_actions = ctk.CTkLabel(actions_card, text="Detected Action Items & Decisions", font=AppTheme.FONT_HEADER, text_color=AppTheme.COLOR_TEXT)
        lbl_actions.grid(row=0, column=0, sticky="w", padx=15, pady=(10, 5))
        
        self.scroll_actions = ctk.CTkScrollableFrame(actions_card, fg_color="transparent")
        self.scroll_actions.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))
        
        # Add column headers inside scrollframe
        self._reset_actions_list("No actions or decisions detected yet.")

    def _build_right_column(self):
        """Constructs the sidebar showing summary updates and active speakers."""
        right_frame = ctk.CTkFrame(self, fg_color="transparent")
        right_frame.grid(row=0, column=1, sticky="nsew", padx=0, pady=0)
        right_frame.grid_rowconfigure(0, weight=3) # Live Summary
        right_frame.grid_rowconfigure(1, weight=1) # Speakers
        right_frame.grid_columnconfigure(0, weight=1)
        
        # 1. Live Summary Panel
        summary_card = ctk.CTkFrame(right_frame, fg_color=AppTheme.COLOR_CARD, border_color=AppTheme.COLOR_BORDER, border_width=1)
        summary_card.grid(row=0, column=0, sticky="nsew", padx=0, pady=(0, 10))
        summary_card.grid_rowconfigure(0, weight=0)
        summary_card.grid_rowconfigure(1, weight=1)
        summary_card.grid_columnconfigure(0, weight=1)
        
        lbl_summary = ctk.CTkLabel(summary_card, text="Live Meeting Summary Brief", font=AppTheme.FONT_HEADER, text_color=AppTheme.COLOR_TEXT)
        lbl_summary.grid(row=0, column=0, sticky="w", padx=15, pady=(10, 5))
        
        self.txt_summary = ctk.CTkTextbox(summary_card, font=AppTheme.FONT_BODY, wrap="word")
        self.txt_summary.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))
        self.txt_summary.insert("1.0", "The live meeting summary brief will update here automatically every 1-2 minutes...")
        self.txt_summary.configure(state="disabled")
        
        # 2. Detected Speakers Panel
        speakers_card = ctk.CTkFrame(right_frame, fg_color=AppTheme.COLOR_CARD, border_color=AppTheme.COLOR_BORDER, border_width=1)
        speakers_card.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
        speakers_card.grid_rowconfigure(0, weight=0)
        speakers_card.grid_rowconfigure(1, weight=1)
        speakers_card.grid_columnconfigure(0, weight=1)
        
        lbl_speakers = ctk.CTkLabel(speakers_card, text="Detected Speakers", font=AppTheme.FONT_HEADER, text_color=AppTheme.COLOR_TEXT)
        lbl_speakers.grid(row=0, column=0, sticky="w", padx=15, pady=(10, 5))
        
        self.scroll_speakers = ctk.CTkScrollableFrame(speakers_card, fg_color="transparent")
        self.scroll_speakers.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))
        
        # Initial empty state
        self._update_speakers_view([])

    def set_recording_state(self, is_recording: bool, is_paused: bool):
        """Toggles buttons and colors based on current recording workflow state."""
        if is_recording:
            self.btn_start.configure(state="disabled", fg_color=AppTheme.COLOR_BORDER)
            self.btn_stop.configure(state="normal")
            self.btn_pause.configure(state="normal", text="Resume" if is_paused else "Pause")
            
            self.mic_status.configure(text_color=AppTheme.COLOR_SUCCESS if not is_paused else AppTheme.COLOR_WARNING)
            self.sys_status.configure(text_color=AppTheme.COLOR_SUCCESS if not is_paused else AppTheme.COLOR_WARNING)
        else:
            self.btn_start.configure(state="normal", fg_color=AppTheme.COLOR_SUCCESS)
            self.btn_stop.configure(state="disabled")
            self.btn_pause.configure(state="disabled", text="Pause")
            
            self.mic_status.configure(text_color=AppTheme.COLOR_TEXT_MUTED)
            self.sys_status.configure(text_color=AppTheme.COLOR_TEXT_MUTED)

    def set_audio_device_labels(self, mic_enabled: bool, sys_enabled: bool):
        """Sets indicators depending on user selections."""
        self.mic_status.configure(text="● Mic Connected" if mic_enabled else "○ Mic Disabled",
                                  text_color=AppTheme.COLOR_SUCCESS if mic_enabled else AppTheme.COLOR_TEXT_MUTED)
        self.sys_status.configure(text="● Sys Audio Connected" if sys_enabled else "○ Sys Audio Disabled",
                                  text_color=AppTheme.COLOR_SUCCESS if sys_enabled else AppTheme.COLOR_TEXT_MUTED)

    def update_timer(self, duration_sec: float):
        """Updates the timer label with a formatted duration string (HH:MM:SS)."""
        seconds = int(duration_sec)
        h = seconds // 3600
        m = (seconds % 3600) // 60
        s = seconds % 60
        self.timer_label.configure(text=f"{h:02d}:{m:02d}:{s:02d}")

    def update_transcript(self, segments: List[Dict[str, Any]]):
        """Appends/updates new transcript blocks in the text frame."""
        self.txt_transcript.configure(state="normal")
        self.txt_transcript.delete("1.0", tk.END)
        
        for seg in segments:
            speaker = seg.get("speaker", "Unknown Speaker")
            text = seg.get("text", "")
            start = seg.get("start_time", 0.0)
            
            m = int(start // 60)
            s = int(start % 60)
            timestamp = f"[{m:02d}:{s:02d}]"
            
            segment_line = f"{timestamp} {speaker}: {text}\n\n"
            self.txt_transcript.insert(tk.END, segment_line)
            
        self.txt_transcript.see(tk.END)  # Scroll to bottom
        self.txt_transcript.configure(state="disabled")

    def update_live_summary(self, summary_data: Dict[str, Any]):
        """Renders live summary parameters and updates the items list."""
        # 1. Update text summary
        self.txt_summary.configure(state="normal")
        self.txt_summary.delete("1.0", tk.END)
        
        summary_txt = summary_data.get("summary", "Summarizing...")
        self.txt_summary.insert("1.0", f"{summary_txt}\n\n")
        
        key_discussion = summary_data.get("key_discussion", [])
        if key_discussion:
            self.txt_summary.insert(tk.END, "KEY TOPICS DISCUSSED:\n")
            for pt in key_discussion:
                self.txt_summary.insert(tk.END, f"• {pt}\n")
            self.txt_summary.insert(tk.END, "\n")
            
        risks = summary_data.get("risks", [])
        if risks:
            self.txt_summary.insert(tk.END, "RISKS / CONCERNS:\n")
            for r in risks:
                self.txt_summary.insert(tk.END, f"⚠ {r}\n")
                
        self.txt_summary.configure(state="disabled")
        
        # 2. Update actions table
        actions = summary_data.get("action_items", [])
        decisions = summary_data.get("decisions", [])
        self._update_actions_and_decisions_view(actions, decisions)

    def _reset_actions_list(self, message: str):
        """Clears action frame components and adds a placeholder message."""
        for child in self.scroll_actions.winfo_children():
            child.destroy()
        placeholder = ctk.CTkLabel(self.scroll_actions, text=message, font=AppTheme.FONT_BODY, text_color=AppTheme.COLOR_TEXT_MUTED)
        placeholder.pack(pady=10)

    def _update_actions_and_decisions_view(self, actions: List[Dict[str, Any]], decisions: List[Dict[str, Any]]):
        """Re-draws action cards and decisions inside the scrollable sub-pane."""
        # Destroy current list elements
        for child in self.scroll_actions.winfo_children():
            child.destroy()
            
        if not actions and not decisions:
            self._reset_actions_list("No actions or decisions detected in the conversation yet.")
            return
            
        # Draw decisions first
        if decisions:
            dec_title = ctk.CTkLabel(self.scroll_actions, text="DECISIONS:", font=AppTheme.FONT_HEADER, text_color=AppTheme.COLOR_SUCCESS)
            dec_title.pack(anchor="w", pady=(0, 5))
            for dec in decisions:
                d_card = ctk.CTkFrame(self.scroll_actions, fg_color=AppTheme.COLOR_CARD_DARK, border_width=1, border_color=AppTheme.COLOR_BORDER)
                d_card.pack(fill="x", pady=2, padx=2)
                
                txt = f"✓ [{dec.get('speaker', 'N/A')}]: {dec.get('decision_text', '')}"
                lbl = ctk.CTkLabel(d_card, text=txt, font=AppTheme.FONT_BODY_BOLD, wraplength=400, justify="left", text_color=AppTheme.COLOR_TEXT)
                lbl.pack(anchor="w", padx=10, pady=5)
                
            ctk.CTkLabel(self.scroll_actions, text="").pack(pady=5) # spacer
            
        # Draw actions
        if actions:
            act_title = ctk.CTkLabel(self.scroll_actions, text="ACTION ITEMS:", font=AppTheme.FONT_HEADER, text_color=AppTheme.COLOR_ACCENT)
            act_title.pack(anchor="w", pady=(0, 5))
            for act in actions:
                a_card = ctk.CTkFrame(self.scroll_actions, fg_color=AppTheme.COLOR_CARD_DARK, border_width=1, border_color=AppTheme.COLOR_BORDER)
                a_card.pack(fill="x", pady=4, padx=2)
                
                # Top row (Speaker / Deadline / Priority)
                top_row = ctk.CTkFrame(a_card, fg_color="transparent")
                top_row.pack(fill="x", padx=10, pady=(5, 2))
                
                spk = act.get("speaker", "Unassigned")
                dl = act.get("deadline", "N/A")
                prio = act.get("priority", "Medium")
                
                lbl_who = ctk.CTkLabel(top_row, text=f"👤 {spk}", font=AppTheme.FONT_BODY_BOLD, text_color=AppTheme.COLOR_ACCENT)
                lbl_who.pack(side="left")
                
                lbl_prio = ctk.CTkLabel(top_row, text=f"[{prio}]", font=AppTheme.FONT_SMALL, 
                                        text_color=AppTheme.COLOR_DANGER if prio.lower() == "high" else AppTheme.COLOR_TEXT_MUTED)
                lbl_prio.pack(side="right", padx=5)
                
                lbl_dl = ctk.CTkLabel(top_row, text=f"📅 {dl}", font=AppTheme.FONT_SMALL, text_color=AppTheme.COLOR_TEXT_MUTED)
                lbl_dl.pack(side="right", padx=5)
                
                # Bottom Row (Task Text)
                lbl_task = ctk.CTkLabel(a_card, text=act.get("task", ""), font=AppTheme.FONT_BODY, 
                                        wraplength=420, justify="left")
                lbl_task.pack(anchor="w", padx=10, pady=(0, 5))

    def update_speakers(self, segments: List[Dict[str, Any]]):
        """Extracts unique speaker names from the segments list and updates the panel."""
        speakers = list(set([s.get("speaker", "Host") for s in segments if s.get("speaker")]))
        self._update_speakers_view(speakers)

    def _update_speakers_view(self, speakers: List[str]):
        """Clears and re-populates the list of speakers."""
        for child in self.scroll_speakers.winfo_children():
            child.destroy()
            
        if not speakers:
            lbl = ctk.CTkLabel(self.scroll_speakers, text="Listening for speakers...", font=AppTheme.FONT_BODY, text_color=AppTheme.COLOR_TEXT_MUTED)
            lbl.pack(pady=10)
            return
            
        for spk in speakers:
            spk_card = ctk.CTkFrame(self.scroll_speakers, fg_color=AppTheme.COLOR_CARD_DARK, height=35)
            spk_card.pack(fill="x", pady=2, padx=2)
            
            lbl = ctk.CTkLabel(spk_card, text=f"  👤 {spk}", font=AppTheme.FONT_BODY_BOLD, text_color=AppTheme.COLOR_TEXT)
            lbl.pack(side="left", fill="y", padx=5, pady=5)
            
            # Simple indicator badge
            badge = ctk.CTkLabel(spk_card, text="Active", text_color=AppTheme.COLOR_SUCCESS, font=AppTheme.FONT_SMALL)
            badge.pack(side="right", padx=10, pady=5)
