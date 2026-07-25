import os
import time
import tkinter as tk
from tkinter import messagebox
# pyrefly: ignore [missing-import]
import customtkinter as ctk
import threading
from typing import List, Dict, Any, Optional

from app.config import settings
from app.ui.theme import AppTheme
from app.ui.dashboard import DashboardPanel
from app.ui.history_panel import HistoryPanel
from app.ui.chat_panel import ChatPanel
from app.ui.settings_panel import SettingsPanel

from app.audio.recorder import AudioRecorder
from app.transcription.transcriber import LiveTranscriber
from app.diarization.diarizer import SpeakerDiarizer
from app.summarization.summarizer import AISummarizer
from app.rag.vector_store import VectorStore
from app.rag.chat_engine import ChatEngine
from app.database.db_manager import DatabaseManager
from app.exports.exporter import MeetingExporter

logger = settings.setup_logger("main_window", settings.LOG_LEVEL)

class MainWindow(ctk.CTk):
    """The central application coordinator. Governs state, UI navigation, and hooks up processing pipelines."""
    
    def __init__(self):
        super().__init__()
        
        # Configure Window
        self.title("AI Meeting Assistant")
        self.geometry("1100x700")
        self.minimum_size = (900, 600)
        
        # Apply global theme settings
        AppTheme.apply_global_theme()
        self.configure(fg_color=AppTheme.COLOR_BG)
        
        # Initialize Core Engines
        self.db = DatabaseManager()
        self.vector_store = VectorStore()
        self.chat_engine = ChatEngine(vector_store=self.vector_store)
        self.recorder = AudioRecorder()
        self.transcriber = LiveTranscriber()
        self.diarizer = SpeakerDiarizer()
        self.summarizer = AISummarizer()
        
        # Meeting recording state variables
        self.is_meeting_active = False
        self.current_meeting_id: Optional[str] = None
        self.current_meeting_title = ""
        self.current_meeting_date = ""
        
        # Real-time segments buffer
        self.live_segments: List[Dict[str, Any]] = []
        self.last_summary_length = 0
        self.summary_interval_seconds = 60 # Run live summary every minute
        self.last_summary_run_time = 0.0
        
        # Sidebar & Navigation Layout
        self.grid_columnconfigure(0, weight=0) # Sidebar
        self.grid_columnconfigure(1, weight=1) # Main Frame
        self.grid_rowconfigure(0, weight=1)
        
        self._build_sidebar()
        self._build_content_panels()
        
        # Select Dashboard by default
        self.select_panel("dashboard")
        
        # Register settings change hooks
        self.settings_panel.on_settings_changed_callback = self._on_settings_reloaded
        
        # Check API authentication warning
        self.after(1000, self._check_first_run_keys)

    def _build_sidebar(self):
        """Constructs left-aligned navigation menu."""
        self.sidebar = ctk.CTkFrame(self, width=200, corner_radius=0, fg_color=AppTheme.COLOR_CARD)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(5, weight=1) # Spacer
        
        # App branding header
        lbl_logo = ctk.CTkLabel(self.sidebar, text="🎙 Meeting AI", font=("Segoe UI", 20, "bold"), text_color=AppTheme.COLOR_ACCENT)
        lbl_logo.grid(row=0, column=0, padx=20, pady=(20, 30))
        
        # Navigation buttons
        self.btn_nav_dashboard = ctk.CTkButton(
            self.sidebar, text="Dashboard", font=AppTheme.FONT_HEADER, height=40,
            fg_color="transparent", text_color=AppTheme.COLOR_TEXT, hover_color=AppTheme.COLOR_BG, anchor="w",
            command=lambda: self.select_panel("dashboard")
        )
        self.btn_nav_dashboard.grid(row=1, column=0, sticky="ew", padx=10, pady=5)
        
        self.btn_nav_history = ctk.CTkButton(
            self.sidebar, text="Meeting History", font=AppTheme.FONT_HEADER, height=40,
            fg_color="transparent", text_color=AppTheme.COLOR_TEXT, hover_color=AppTheme.COLOR_BG, anchor="w",
            command=lambda: self.select_panel("history")
        )
        self.btn_nav_history.grid(row=2, column=0, sticky="ew", padx=10, pady=5)
        
        self.btn_nav_chat = ctk.CTkButton(
            self.sidebar, text="AI Q&A Chat", font=AppTheme.FONT_HEADER, height=40,
            fg_color="transparent", text_color=AppTheme.COLOR_TEXT, hover_color=AppTheme.COLOR_BG, anchor="w",
            command=lambda: self.select_panel("chat")
        )
        self.btn_nav_chat.grid(row=3, column=0, sticky="ew", padx=10, pady=5)
        
        self.btn_nav_settings = ctk.CTkButton(
            self.sidebar, text="Settings", font=AppTheme.FONT_HEADER, height=40,
            fg_color="transparent", text_color=AppTheme.COLOR_TEXT, hover_color=AppTheme.COLOR_BG, anchor="w",
            command=lambda: self.select_panel("settings")
        )
        self.btn_nav_settings.grid(row=4, column=0, sticky="ew", padx=10, pady=5)
        
        # Status Label in footer
        self.lbl_status = ctk.CTkLabel(self.sidebar, text="Status: Idle", font=AppTheme.FONT_SMALL, text_color=AppTheme.COLOR_TEXT_MUTED)
        self.lbl_status.grid(row=6, column=0, padx=20, pady=15)

    def _build_content_panels(self):
        """Constructs right-aligned content area frames."""
        self.content_container = ctk.CTkFrame(self, fg_color="transparent")
        self.content_container.grid(row=0, column=1, sticky="nsew", padx=15, pady=15)
        self.content_container.grid_columnconfigure(0, weight=1)
        self.content_container.grid_rowconfigure(0, weight=1)
        
        # Dashboard frame
        self.dashboard_panel = DashboardPanel(
            self.content_container,
            start_callback=self.start_meeting,
            stop_callback=self.stop_meeting,
            pause_callback=self.pause_meeting
        )
        self.dashboard_panel.grid(row=0, column=0, sticky="nsew")
        
        # History frame
        self.history_panel = HistoryPanel(self.content_container, self.db, self.vector_store)
        self.history_panel.grid(row=0, column=0, sticky="nsew")
        
        # Chat frame
        self.chat_panel = ChatPanel(self.content_container, self.db, self.chat_engine)
        self.chat_panel.grid(row=0, column=0, sticky="nsew")
        
        # Settings frame
        self.settings_panel = SettingsPanel(self.content_container)
        self.settings_panel.grid(row=0, column=0, sticky="nsew")
        
        # Update dashboard indicators
        self._update_recorder_device_labels()

    def select_panel(self, panel_name: str):
        """Displays chosen frame on top and styles sidebar indicators."""
        # Reset navigation backgrounds
        for btn in [self.btn_nav_dashboard, self.btn_nav_history, self.btn_nav_chat, self.btn_nav_settings]:
            btn.configure(fg_color="transparent")
            
        # Select target frame and highlight button
        if panel_name == "dashboard":
            self.dashboard_panel.lift()
            self.btn_nav_dashboard.configure(fg_color=AppTheme.COLOR_ACCENT)
        elif panel_name == "history":
            self.history_panel.lift()
            self.btn_nav_history.configure(fg_color=AppTheme.COLOR_ACCENT)
            self.history_panel.refresh_list()
        elif panel_name == "chat":
            self.chat_panel.lift()
            self.btn_nav_chat.configure(fg_color=AppTheme.COLOR_ACCENT)
            self.chat_panel.refresh_meetings_dropdown()
        elif panel_name == "settings":
            self.settings_panel.lift()
            self.btn_nav_settings.configure(fg_color=AppTheme.COLOR_ACCENT)

    def _update_recorder_device_labels(self):
        """Pushes current microphone and loopback setting labels to the Dashboard indicators."""
        mic_id, sys_id = self.settings_panel.get_selected_devices_ids()
        self.dashboard_panel.set_audio_device_labels(mic_id is not None, sys_id is not None)

    def _on_settings_reloaded(self):
        """Handles theme and path resets after user saves configuration settings."""
        self._update_recorder_device_labels()
        # Sync api keys in engines
        self.chat_engine.api_key = settings.OPENAI_API_KEY
        self.chat_engine.client = None
        if settings.OPENAI_API_KEY:
            # pyrefly: ignore [missing-import]
            from openai import OpenAI
            self.chat_engine.client = OpenAI(api_key=settings.OPENAI_API_KEY)
            
        self.summarizer.api_key = settings.OPENAI_API_KEY
        self.summarizer.client = None
        if settings.OPENAI_API_KEY:
            # pyrefly: ignore [missing-import]
            from openai import OpenAI
            self.summarizer.client = OpenAI(api_key=settings.OPENAI_API_KEY)
            
        self.diarizer.hf_token = settings.HF_TOKEN
        self.diarizer.pyannote_pipeline = None
        self.diarizer.is_pyannote_loaded = False
        if settings.HF_TOKEN:
            self.diarizer._load_pyannote()
            
        logger.info("Engines config updated after settings reload.")

    def _check_first_run_keys(self):
        """Displays warning alert box if API tokens are missing from configurations."""
        if not settings.OPENAI_API_KEY:
            messagebox.showwarning(
                "API Key Required",
                "OpenAI API Key is not set. Summarization and RAG chat features will run in local offline fallback mode.\n"
                "You can configure your API Key in the Settings tab."
            )

    # =========================================================================
    # Meeting Recording Flow
    # =========================================================================
    
    def start_meeting(self):
        """Asks for meeting name, prepares files, and initiates audio recorders + Whisper threads."""
        if self.is_meeting_active:
            return
            
        # 1. Prompt for meeting title
        dialog = ctk.CTkInputDialog(text="Enter Meeting Title / Topic:", title="Start New Meeting")
        title_input = dialog.get_input()
        
        # If canceled
        if title_input is None:
            return
            
        self.current_meeting_title = title_input.strip() if title_input.strip() else "Untitled Meeting"
        
        # 2. Prepare metadata
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        self.current_meeting_id = f"meeting_{timestamp}"
        self.current_meeting_date = time.strftime("%Y-%m-%d %H:%M")
        
        # Create output audio filepath
        meeting_folder = os.path.join(settings.MEETINGS_DIR, self.current_meeting_id)
        os.makedirs(meeting_folder, exist_ok=True)
        audio_filepath = os.path.join(meeting_folder, "audio.wav")
        
        # 3. Pull hardware selects
        mic_id, sys_id = self.settings_panel.get_selected_devices_ids()
        
        if mic_id is None and sys_id is None:
            messagebox.showerror("Error", "Neither Microphone nor Desktop audio outputs are selected. Go to Settings to enable at least one device.")
            return
            
        # 4. Start recording
        logger.info("Starting meeting '%s' (%s)", self.current_meeting_title, self.current_meeting_id)
        success = self.recorder.start(output_filepath=audio_filepath, mic_id=mic_id, sys_id=sys_id)
        
        if not success:
            messagebox.showerror("Audio Error", "Failed to start audio recording streams. Verify selected hardware in settings.")
            return
            
        # 5. Start live Whisper transcriber
        self.live_segments = []
        self.last_summary_length = 0
        self.last_summary_run_time = time.time()
        self.diarizer.reset()
        
        trans_success = self.transcriber.start(self.recorder.mixed_queue, self.on_transcription_segment)
        if not trans_success:
            logger.error("Whisper live transcriber failed to boot.")
            self.recorder.stop()
            messagebox.showerror("Engine Error", "Failed to load speech models.")
            return
            
        # 6. Adjust state variables
        self.is_meeting_active = True
        self.lbl_status.configure(text="Status: Recording", text_color=AppTheme.COLOR_DANGER)
        self.dashboard_panel.set_recording_state(is_recording=True, is_paused=False)
        self.dashboard_panel._reset_actions_list("Listening to conversation for items...")
        
        # Begin timer tick loop
        self.update_running_timer()

    def pause_meeting(self):
        """Pauses or resumes ongoing recording session."""
        if not self.is_meeting_active:
            return
            
        if self.recorder.is_paused:
            self.recorder.resume()
            self.lbl_status.configure(text="Status: Recording", text_color=AppTheme.COLOR_DANGER)
            self.dashboard_panel.set_recording_state(is_recording=True, is_paused=False)
        else:
            self.recorder.pause()
            self.lbl_status.configure(text="Status: Paused", text_color=AppTheme.COLOR_WARNING)
            self.dashboard_panel.set_recording_state(is_recording=True, is_paused=True)

    def stop_meeting(self):
        """Halts recorders, closes Whisper threads, runs diarization clustering, computes AI summaries, and builds local reports."""
        if not self.is_meeting_active:
            return
            
        self.is_meeting_active = False
        self.lbl_status.configure(text="Status: Processing...", text_color=AppTheme.COLOR_ACCENT)
        self.update_idletasks()
        
        # 1. Stop Whisper
        self.transcriber.stop()
        
        # 2. Stop audio recording
        duration = self.recorder.stop()
        
        # Show progress dialog or disable dashboard controls
        self.dashboard_panel.set_recording_state(is_recording=False, is_paused=False)
        
        # 3. Post-Process Speaker Diarization
        logger.info("Executing final speaker diarization alignment...")
        final_segments = self.diarizer.diarize_segments_live(self.live_segments, self.recorder)
        
        # 4. Generate Final AI Summaries & Meeting Minutes (asynchronous execution)
        meeting_id = self.current_meeting_id
        title = self.current_meeting_title
        date = self.current_meeting_date
        
        threading.Thread(
            target=self._process_post_meeting_save,
            args=(meeting_id, title, date, duration, final_segments),
            name="MeetingPostProcessor",
            daemon=True
        ).start()

    def _process_post_meeting_save(self, meeting_id: str, title: str, date: str, 
                                   duration: float, segments: List[Dict[str, Any]]):
        """Processes summarization, databases commits, vector searches, and default PDF/DOCX exports in a background worker."""
        try:
            logger.info("Post-processing thread started for meeting: %s", meeting_id)
            
            # Generate minutes
            minutes = self.summarizer.generate_final_minutes(segments, title, date)
            
            # Form default meeting folder paths
            folder = os.path.join(settings.MEETINGS_DIR, meeting_id)
            audio_path = os.path.join(folder, "audio.wav")
            pdf_path = os.path.join(folder, "report.pdf")
            docx_path = os.path.join(folder, "report.docx")
            transcript_path = os.path.join(folder, "transcript.txt")
            
            # Write plain text transcript
            try:
                with open(transcript_path, "w", encoding="utf-8") as f:
                    for s in segments:
                        f.write(f"[{s['start_time']:.1f}s - {s['end_time']:.1f}s] {s['speaker']}: {s['text']}\n")
            except Exception as e:
                logger.error("Failed to write transcript txt: %s", e)
                
            # Build meeting data package
            meeting_data = {
                "id": meeting_id,
                "title": title,
                "date": date,
                "duration_seconds": int(duration),
                "audio_path": audio_path,
                "pdf_path": pdf_path,
                "docx_path": docx_path,
                "summary": minutes.get("executive_summary", "No summary generated."),
                "agenda": minutes.get("agenda", "General discussion."),
                "participants": minutes.get("participants", []),
                "transcript": segments,
                "decisions": minutes.get("decisions", []),
                "action_items": minutes.get("action_items", [])
            }
            
            # Generate report files
            logger.info("Generating default PDF and DOCX minutes exports...")
            MeetingExporter.export_to_docx(meeting_data, docx_path)
            MeetingExporter.export_to_pdf(meeting_data, pdf_path)
            
            # Commit to SQLite
            logger.info("Saving meeting package to SQLite database...")
            self.db.create_meeting(
                meeting_id=meeting_id,
                title=title,
                date_str=date,
                audio_path=audio_path,
                transcript_path=transcript_path,
                pdf_path=pdf_path,
                docx_path=docx_path,
                summary=meeting_data["summary"],
                agenda=meeting_data["agenda"],
                participants=meeting_data["participants"]
            )
            self.db.update_meeting_metadata(meeting_id, duration_seconds=int(duration))
            self.db.add_transcript_segments(meeting_id, segments)
            self.db.add_action_items(meeting_id, meeting_data["action_items"])
            self.db.add_decisions(meeting_id, meeting_data["decisions"])
            
            # Index text segments into Vector Store for semantic RAG QA
            logger.info("Indexing transcripts into Vector Store...")
            self.vector_store.add_segments(meeting_id, segments)
            
            logger.info("Meeting post-processing and storage complete.")
            
            # Notify main loop
            self.after(0, lambda: self._on_post_processing_complete(title))
            
        except Exception as e:
            logger.error("Post processing failed: %s", e, exc_info=True)
            self.after(0, lambda: self._on_post_processing_error(str(e)))

    def _on_post_processing_complete(self, title: str):
        """Displays completion notification box and resets Dashboard panels."""
        self.lbl_status.configure(text="Status: Idle", text_color=AppTheme.COLOR_TEXT_MUTED)
        messagebox.showinfo("Meeting Saved", f"Meeting '{title}' saved successfully!\n\nAll minutes and summaries have been recorded and default PDF/DOCX reports have been saved in the local folders.")
        
        # Refresh tabs list if active
        self.history_panel.refresh_list()
        self.chat_panel.refresh_meetings_dropdown()
        
        # Reset Dashboard
        self.dashboard_panel.update_timer(0.0)
        
    def _on_post_processing_error(self, error: str):
        """Displays error boxes if post-meeting workers fail."""
        self.lbl_status.configure(text="Status: Idle", text_color=AppTheme.COLOR_TEXT_MUTED)
        messagebox.showerror("Processing Error", f"Post-processing failed: {error}")

    def update_running_timer(self):
        """Recursively polls the recorder elapsed duration every 50ms and runs live AI summarization every 60s."""
        if not self.is_meeting_active:
            return
            
        duration = self.recorder.get_current_duration()
        self.dashboard_panel.update_timer(duration)
        
        # Run periodic live summarization every minute
        current_time = time.time()
        if not self.recorder.is_paused and (current_time - self.last_summary_run_time >= self.summary_interval_seconds):
            if len(self.live_segments) > self.last_summary_length:
                self.last_summary_length = len(self.live_segments)
                self.last_summary_run_time = current_time
                
                # Dispatch live summary task in background
                segments_copy = self.live_segments.copy()
                threading.Thread(
                    target=self._process_live_summary_thread,
                    args=(segments_copy,),
                    name="LiveSummarizerThread",
                    daemon=True
                ).start()
                
        # Re-schedule timer check
        self.after(50, self.update_running_timer)

    def _process_live_summary_thread(self, segments: List[Dict[str, Any]]):
        """Pushes transcript to GPT/fallback and writes live summary parameters back to UI."""
        try:
            logger.info("Executing periodic live summarization...")
            summary = self.summarizer.generate_live_summary(segments)
            
            # Update Dashboard in main thread
            self.after(0, lambda: self.dashboard_panel.update_live_summary(summary))
        except Exception as e:
            logger.warning("Periodic summary update failed: %s", e)

    def on_transcription_segment(self, data: Dict[str, Any]):
        """Receives live text segments from Whisper thread, updates active lists, and redraws logs."""
        new_segments = data.get("segments", [])
        if not new_segments:
            return
            
        # Update live list
        # In a real-time sliding window, the last segments can be drafts.
        # For simplicity and clean layout, we replace segments list or append them.
        # We can map speakers to the segments on-the-fly using diarizer fallback model.
        # Let's run live speaker diarization mapping
        processed_segments = self.diarizer.diarize_segments_live(new_segments, self.recorder)
        
        self.live_segments = processed_segments
        
        # Update GUI elements in dashboard
        self.dashboard_panel.update_transcript(self.live_segments)
        self.dashboard_panel.update_speakers(self.live_segments)
