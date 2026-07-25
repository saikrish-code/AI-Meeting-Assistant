import os
import tkinter as tk
from tkinter import messagebox, filedialog
import customtkinter as ctk
from typing import List, Dict, Any, Optional
from app.ui.theme import AppTheme
from app.database.db_manager import DatabaseManager
from app.exports.exporter import MeetingExporter
from app.rag.vector_store import VectorStore

class HistoryPanel(ctk.CTkFrame):
    """Browses past meetings, displays transcripts/summaries, and handles exporting files."""
    
    def __init__(self, parent: Any, db_manager: DatabaseManager, vector_store: VectorStore):
        super().__init__(parent, fg_color="transparent")
        
        self.db = db_manager
        self.vector_store = vector_store
        
        # State
        self.meetings: List[Dict[str, Any]] = []
        self.selected_meeting: Optional[Dict[str, Any]] = None
        
        # Configure layout (2 Columns: Left = search & list, Right = detailed preview)
        self.grid_columnconfigure(0, weight=1, minsize=250)
        self.grid_columnconfigure(1, weight=2, minsize=450)
        self.grid_rowconfigure(0, weight=1)
        
        self._build_left_list_pane()
        self._build_right_preview_pane()
        
        # Load history
        self.refresh_list()

    def _build_left_list_pane(self):
        """Constructs search bar and meeting history list sidebar."""
        left_frame = ctk.CTkFrame(self, fg_color="transparent")
        left_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10), pady=0)
        left_frame.grid_rowconfigure(0, weight=0) # Search bar
        left_frame.grid_rowconfigure(1, weight=1) # Scroll list
        left_frame.grid_columnconfigure(0, weight=1)
        
        # Search area
        search_card = ctk.CTkFrame(left_frame, fg_color=AppTheme.COLOR_CARD, border_color=AppTheme.COLOR_BORDER, border_width=1)
        search_card.grid(row=0, column=0, sticky="ew", padx=0, pady=(0, 10))
        
        self.ent_search = ctk.CTkEntry(search_card, placeholder_text="Search meetings...", font=AppTheme.FONT_BODY)
        self.ent_search.pack(side="left", fill="x", expand=True, padx=(10, 5), pady=10)
        self.ent_search.bind("<Return>", lambda e: self.perform_search())
        
        btn_search = ctk.CTkButton(search_card, text="🔍", width=40, font=AppTheme.FONT_BODY_BOLD, command=self.perform_search)
        btn_search.pack(side="right", padx=(0, 10), pady=10)
        
        # Scrollable list card
        list_card = ctk.CTkFrame(left_frame, fg_color=AppTheme.COLOR_CARD, border_color=AppTheme.COLOR_BORDER, border_width=1)
        list_card.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
        list_card.grid_rowconfigure(0, weight=1)
        list_card.grid_columnconfigure(0, weight=1)
        
        self.scroll_list = ctk.CTkScrollableFrame(list_card, fg_color="transparent")
        self.scroll_list.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)

    def _build_right_preview_pane(self):
        """Constructs the detailed preview panel with tab selectors and exports."""
        self.preview_card = ctk.CTkFrame(self, fg_color=AppTheme.COLOR_CARD, border_color=AppTheme.COLOR_BORDER, border_width=1)
        self.preview_card.grid(row=0, column=1, sticky="nsew", padx=0, pady=0)
        self.preview_card.grid_columnconfigure(0, weight=1)
        self.preview_card.grid_rowconfigure(0, weight=0) # Title header
        self.preview_card.grid_rowconfigure(1, weight=1) # Contents (Tabs)
        self.preview_card.grid_rowconfigure(2, weight=0) # Footer actions
        
        # 1. Header Area
        self.hdr_frame = ctk.CTkFrame(self.preview_card, fg_color="transparent")
        self.hdr_frame.grid(row=0, column=0, sticky="ew", padx=15, pady=15)
        
        self.lbl_title = ctk.CTkLabel(self.hdr_frame, text="No Meeting Selected", font=AppTheme.FONT_TITLE, text_color=AppTheme.COLOR_TEXT)
        self.lbl_title.pack(anchor="w")
        
        self.lbl_meta = ctk.CTkLabel(self.hdr_frame, text="Select a meeting from the history list to inspect its contents.", font=AppTheme.FONT_BODY, text_color=AppTheme.COLOR_TEXT_MUTED)
        self.lbl_meta.pack(anchor="w", pady=(5, 0))
        
        # 2. Content Tabs
        self.tabs = ctk.CTkTabview(self.preview_card, fg_color="transparent")
        self.tabs.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 10))
        
        self.tabs.add("Summary")
        self.tabs.add("Action Items & Decisions")
        self.tabs.add("Transcript Log")
        
        # Configure Tab 1: Summary Text
        self.tabs.tab("Summary").grid_columnconfigure(0, weight=1)
        self.tabs.tab("Summary").grid_rowconfigure(0, weight=1)
        self.txt_summary = ctk.CTkTextbox(self.tabs.tab("Summary"), font=AppTheme.FONT_BODY, wrap="word")
        self.txt_summary.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        
        # Configure Tab 2: Action Items & Decisions List
        self.tabs.tab("Action Items & Decisions").grid_columnconfigure(0, weight=1)
        self.tabs.tab("Action Items & Decisions").grid_rowconfigure(0, weight=1)
        self.scroll_actions = ctk.CTkScrollableFrame(self.tabs.tab("Action Items & Decisions"), fg_color="transparent")
        self.scroll_actions.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        
        # Configure Tab 3: Transcript Text
        self.tabs.tab("Transcript Log").grid_columnconfigure(0, weight=1)
        self.tabs.tab("Transcript Log").grid_rowconfigure(0, weight=1)
        self.txt_transcript = ctk.CTkTextbox(self.tabs.tab("Transcript Log"), font=AppTheme.FONT_BODY, wrap="word")
        self.txt_transcript.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)

        # 3. Footer Operations Frame
        self.footer_frame = ctk.CTkFrame(self.preview_card, fg_color="transparent")
        self.footer_frame.grid(row=2, column=0, sticky="ew", padx=15, pady=15)
        
        # Export label & options
        lbl_export = ctk.CTkLabel(self.footer_frame, text="Export:", font=AppTheme.FONT_BODY_BOLD)
        lbl_export.pack(side="left", padx=5)
        
        self.btn_export_pdf = ctk.CTkButton(self.footer_frame, text="PDF", width=60, command=lambda: self.export_meeting("pdf"))
        self.btn_export_pdf.pack(side="left", padx=5)
        
        self.btn_export_docx = ctk.CTkButton(self.footer_frame, text="DOCX", width=60, command=lambda: self.export_meeting("docx"))
        self.btn_export_docx.pack(side="left", padx=5)
        
        self.btn_export_md = ctk.CTkButton(self.footer_frame, text="Markdown", width=80, command=lambda: self.export_meeting("md"))
        self.btn_export_md.pack(side="left", padx=5)
        
        self.btn_export_txt = ctk.CTkButton(self.footer_frame, text="TXT", width=60, command=lambda: self.export_meeting("txt"))
        self.btn_export_txt.pack(side="left", padx=5)
        
        # Delete meeting button
        self.btn_delete = ctk.CTkButton(
            self.footer_frame, text="Delete Meeting", fg_color=AppTheme.COLOR_DANGER,
            hover_color=("#DC2626", "#B91C1C"), width=120, command=self.delete_current_meeting
        )
        self.btn_delete.pack(side="right", padx=5)
        
        self._toggle_preview_controls(state="disabled")

    def _toggle_preview_controls(self, state: str):
        """Enables/disables buttons depending on whether a valid meeting is loaded."""
        self.btn_export_pdf.configure(state=state)
        self.btn_export_docx.configure(state=state)
        self.btn_export_md.configure(state=state)
        self.btn_export_txt.configure(state=state)
        self.btn_delete.configure(state=state)

    def refresh_list(self):
        """Fetches the updated meeting log list from SQL and updates the list frame."""
        # Clean current children
        for child in self.scroll_list.winfo_children():
            child.destroy()
            
        self.meetings = self.db.get_all_meetings()
        
        if not self.meetings:
            lbl = ctk.CTkLabel(self.scroll_list, text="No meetings recorded yet.", font=AppTheme.FONT_BODY, text_color=AppTheme.COLOR_TEXT_MUTED)
            lbl.pack(pady=20)
            return
            
        for meeting in self.meetings:
            meeting_id = meeting["id"]
            
            # Card container
            card = ctk.CTkFrame(self.scroll_list, fg_color=AppTheme.COLOR_CARD_DARK, border_width=1, border_color=AppTheme.COLOR_BORDER)
            card.pack(fill="x", pady=4, padx=2)
            
            # Text layout inside card
            lbl_title = ctk.CTkLabel(card, text=meeting["title"], font=AppTheme.FONT_BODY_BOLD, text_color=AppTheme.COLOR_TEXT, anchor="w")
            lbl_title.pack(fill="x", padx=10, pady=(8, 2))
            
            # Duration & Date metadata
            m = int(meeting.get("duration_seconds", 0) // 60)
            s = int(meeting.get("duration_seconds", 0) % 60)
            duration_str = f"{m}m {s}s"
            
            sub_text = f"📅 {meeting['date']} | ⏱ {duration_str}"
            lbl_sub = ctk.CTkLabel(card, text=sub_text, font=AppTheme.FONT_SMALL, text_color=AppTheme.COLOR_TEXT_MUTED, anchor="w")
            lbl_sub.pack(fill="x", padx=10, pady=(0, 8))
            
            # Bind click events to select meeting
            for widget in (card, lbl_title, lbl_sub):
                widget.bind("<Button-1>", lambda event, m_id=meeting_id: self.select_meeting(m_id))

    def perform_search(self):
        """Filters the database list by query match and redraws cards."""
        query = self.ent_search.get().strip()
        if not query:
            self.refresh_list()
            return
            
        for child in self.scroll_list.winfo_children():
            child.destroy()
            
        self.meetings = self.db.search_meetings(query)
        
        if not self.meetings:
            lbl = ctk.CTkLabel(self.scroll_list, text="No matches found.", font=AppTheme.FONT_BODY, text_color=AppTheme.COLOR_TEXT_MUTED)
            lbl.pack(pady=20)
            return
            
        for meeting in self.meetings:
            meeting_id = meeting["id"]
            card = ctk.CTkFrame(self.scroll_list, fg_color=AppTheme.COLOR_CARD_DARK, border_width=1, border_color=AppTheme.COLOR_BORDER)
            card.pack(fill="x", pady=4, padx=2)
            
            lbl_title = ctk.CTkLabel(card, text=meeting["title"], font=AppTheme.FONT_BODY_BOLD, text_color=AppTheme.COLOR_TEXT, anchor="w")
            lbl_title.pack(fill="x", padx=10, pady=(8, 2))
            
            m = int(meeting.get("duration_seconds", 0) // 60)
            s = int(meeting.get("duration_seconds", 0) % 60)
            sub_text = f"📅 {meeting['date']} | ⏱ {m}m {s}s"
            
            lbl_sub = ctk.CTkLabel(card, text=sub_text, font=AppTheme.FONT_SMALL, text_color=AppTheme.COLOR_TEXT_MUTED, anchor="w")
            lbl_sub.pack(fill="x", padx=10, pady=(0, 8))
            
            for widget in (card, lbl_title, lbl_sub):
                widget.bind("<Button-1>", lambda event, m_id=meeting_id: self.select_meeting(m_id))

    def select_meeting(self, meeting_id: str):
        """Fetches complete meeting information (transcripts, actions) and renders preview panes."""
        meeting = self.db.get_meeting(meeting_id)
        if not meeting:
            messagebox.showerror("Error", "Could not load meeting details.")
            return
            
        self.selected_meeting = meeting
        
        # 1. Update Headers
        self.lbl_title.configure(text=meeting["title"])
        
        m = int(meeting.get("duration_seconds", 0) // 60)
        s = int(meeting.get("duration_seconds", 0) % 60)
        dur_str = f"{m}m {s}s"
        participants_str = ", ".join(meeting.get("participants", []))
        meta_str = f"📅 {meeting['date']}  |  ⏱ {dur_str}  |  👥 {participants_str}"
        self.lbl_meta.configure(text=meta_str)
        
        # 2. Update Tab 1: Summary Box
        self.txt_summary.configure(state="normal")
        self.txt_summary.delete("1.0", tk.END)
        
        self.txt_summary.insert(tk.END, "EXECUTIVE SUMMARY:\n")
        self.txt_summary.insert(tk.END, meeting.get("summary", "No summary generated.") + "\n\n")
        
        agenda = meeting.get("agenda", "General discussion.")
        if agenda:
            self.txt_summary.insert(tk.END, f"AGENDA:\n{agenda}\n\n")
            
        self.txt_summary.configure(state="disabled")
        
        # 3. Update Tab 2: Action Items & Decisions list
        for child in self.scroll_actions.winfo_children():
            child.destroy()
            
        decisions = meeting.get("decisions", [])
        action_items = meeting.get("action_items", [])
        
        if not decisions and not action_items:
            lbl = ctk.CTkLabel(self.scroll_actions, text="No decisions or action items recorded.", font=AppTheme.FONT_BODY, text_color=AppTheme.COLOR_TEXT_MUTED)
            lbl.pack(pady=20)
        else:
            if decisions:
                lbl_d = ctk.CTkLabel(self.scroll_actions, text="DECISIONS:", font=AppTheme.FONT_HEADER, text_color=AppTheme.COLOR_SUCCESS)
                lbl_d.pack(anchor="w", pady=(0, 5))
                for dec in decisions:
                    d_card = ctk.CTkFrame(self.scroll_actions, fg_color=AppTheme.COLOR_CARD_DARK, border_width=1, border_color=AppTheme.COLOR_BORDER)
                    d_card.pack(fill="x", pady=2, padx=2)
                    lbl = ctk.CTkLabel(d_card, text=f"✓ [{dec.get('speaker', 'N/A')}]: {dec.get('decision_text', '')}", 
                                       font=AppTheme.FONT_BODY_BOLD, wraplength=500, justify="left")
                    lbl.pack(anchor="w", padx=10, pady=5)
                ctk.CTkLabel(self.scroll_actions, text="").pack(pady=5)
                
            if action_items:
                lbl_a = ctk.CTkLabel(self.scroll_actions, text="ACTION ITEMS:", font=AppTheme.FONT_HEADER, text_color=AppTheme.COLOR_ACCENT)
                lbl_a.pack(anchor="w", pady=(0, 5))
                for item in action_items:
                    a_card = ctk.CTkFrame(self.scroll_actions, fg_color=AppTheme.COLOR_CARD_DARK, border_width=1, border_color=AppTheme.COLOR_BORDER)
                    a_card.pack(fill="x", pady=4, padx=2)
                    
                    row = ctk.CTkFrame(a_card, fg_color="transparent")
                    row.pack(fill="x", padx=10, pady=(5, 2))
                    
                    lbl_who = ctk.CTkLabel(row, text=f"👤 {item.get('speaker', 'Unassigned')}", font=AppTheme.FONT_BODY_BOLD, text_color=AppTheme.COLOR_ACCENT)
                    lbl_who.pack(side="left")
                    
                    lbl_prio = ctk.CTkLabel(row, text=f"[{item.get('priority', 'Medium')}]", font=AppTheme.FONT_SMALL, 
                                            text_color=AppTheme.COLOR_DANGER if item.get('priority', '').lower() == "high" else AppTheme.COLOR_TEXT_MUTED)
                    lbl_prio.pack(side="right", padx=5)
                    
                    lbl_dl = ctk.CTkLabel(row, text=f"📅 {item.get('deadline', 'N/A')}", font=AppTheme.FONT_SMALL, text_color=AppTheme.COLOR_TEXT_MUTED)
                    lbl_dl.pack(side="right", padx=5)
                    
                    lbl_task = ctk.CTkLabel(a_card, text=item.get("task", ""), font=AppTheme.FONT_BODY, wraplength=520, justify="left")
                    lbl_task.pack(anchor="w", padx=10, pady=(0, 5))
                    
        # 4. Update Tab 3: Transcript Text
        self.txt_transcript.configure(state="normal")
        self.txt_transcript.delete("1.0", tk.END)
        for s in meeting.get("transcript", []):
            m = int(s.get("start_time", 0.0) // 60)
            sec = int(s.get("start_time", 0.0) % 60)
            timestamp = f"[{m:02d}:{sec:02d}]"
            self.txt_transcript.insert(tk.END, f"{timestamp} {s.get('speaker', 'Unknown')}: {s.get('text', '')}\n\n")
        self.txt_transcript.configure(state="disabled")
        
        # Enable actions in footer
        self._toggle_preview_controls(state="normal")

    def export_meeting(self, file_format: str):
        """Invokes filedialog pickers and exports meeting records via Exporter module."""
        if not self.selected_meeting:
            return
            
        default_filename = f"{self.selected_meeting['title'].lower().replace(' ', '_')}_minutes.{file_format}"
        
        filetypes = []
        if file_format == "pdf": filetypes = [("PDF Files", "*.pdf")]
        elif file_format == "docx": filetypes = [("Word Documents", "*.docx")]
        elif file_format == "md": filetypes = [("Markdown Files", "*.md")]
        elif file_format == "txt": filetypes = [("Text Files", "*.txt")]
        
        save_path = filedialog.asksaveasfilename(
            initialfile=default_filename,
            filetypes=filetypes,
            defaultextension=f".{file_format}"
        )
        
        if not save_path:
            return
            
        logger.info("Exporting meeting %s to: %s", self.selected_meeting["id"], save_path)
        
        success = False
        if file_format == "pdf":
            success = MeetingExporter.export_to_pdf(self.selected_meeting, save_path)
        elif file_format == "docx":
            success = MeetingExporter.export_to_docx(self.selected_meeting, save_path)
        elif file_format == "md":
            success = MeetingExporter.export_to_markdown(self.selected_meeting, save_path)
        elif file_format == "txt":
            success = MeetingExporter.export_to_txt(self.selected_meeting, save_path)
            
        if success:
            messagebox.showinfo("Export Successful", f"Document exported successfully to:\n{save_path}")
        else:
            messagebox.showerror("Export Failed", "Could not generate or save the export file.")

    def delete_current_meeting(self):
        """Prompts delete warnings, drops databases records, deletes local audio/vector files, and updates UI."""
        if not self.selected_meeting:
            return
            
        meeting_id = self.selected_meeting["id"]
        confirm = messagebox.askyesno(
            "Confirm Deletion",
            f"Are you sure you want to permanently delete the meeting '{self.selected_meeting['title']}'?\n"
            "This will delete all SQL summaries, transcript records, and vector embeddings.",
            icon="warning"
        )
        
        if not confirm:
            return
            
        # Delete audio file if it exists
        audio_path = self.selected_meeting.get("audio_path")
        if audio_path and os.path.exists(audio_path):
            try:
                os.remove(audio_path)
                logger.info("Deleted audio file at: %s", audio_path)
            except Exception as e:
                logger.warning("Failed to delete audio file: %s", e)
                
        # Delete pdf and docx from disk if default generated paths exist
        pdf_path = self.selected_meeting.get("pdf_path")
        if pdf_path and os.path.exists(pdf_path):
            try: os.remove(pdf_path)
            except: pass
        docx_path = self.selected_meeting.get("docx_path")
        if docx_path and os.path.exists(docx_path):
            try: os.remove(docx_path)
            except: pass
            
        # Clear vector database references
        self.vector_store.clear_meeting(meeting_id)
        
        # Clear database records
        success = self.db.delete_meeting(meeting_id)
        
        if success:
            messagebox.showinfo("Deleted", "Meeting records deleted successfully.")
            self.selected_meeting = None
            self.lbl_title.configure(text="No Meeting Selected")
            self.lbl_meta.configure(text="Select a meeting from the history list to inspect its contents.")
            self.txt_summary.configure(state="normal")
            self.txt_summary.delete("1.0", tk.END)
            self.txt_summary.configure(state="disabled")
            
            for child in self.scroll_actions.winfo_children():
                child.destroy()
                
            self.txt_transcript.configure(state="normal")
            self.txt_transcript.delete("1.0", tk.END)
            self.txt_transcript.configure(state="disabled")
            
            self._toggle_preview_controls(state="disabled")
            self.refresh_list()
        else:
            messagebox.showerror("Error", "Failed to delete meeting records from database.")
