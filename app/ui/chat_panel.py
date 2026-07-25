import tkinter as tk
import customtkinter as ctk
import threading
from typing import List, Dict, Any, Optional
from app.ui.theme import AppTheme
from app.database.db_manager import DatabaseManager
from app.rag.chat_engine import ChatEngine

class ChatPanel(ctk.CTkFrame):
    """The interactive RAG Chat interface for querying meeting context semantically."""
    
    def __init__(self, parent: Any, db_manager: DatabaseManager, chat_engine: ChatEngine):
        super().__init__(parent, fg_color="transparent")
        
        self.db = db_manager
        self.chat_engine = chat_engine
        
        # State
        self.meetings_list: List[Dict[str, Any]] = []
        self.selected_meeting_id: Optional[str] = None
        
        # Configure layout (Main column structure)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0) # Meeting selector
        self.grid_rowconfigure(1, weight=1) # Chat history area
        self.grid_rowconfigure(2, weight=0) # Input bar
        
        self._build_header()
        self._build_chat_display()
        self._build_input_bar()
        
        # Load meetings into dropdown
        self.refresh_meetings_dropdown()

    def _build_header(self):
        """Constructs meeting dropdown selector bar."""
        selector_card = ctk.CTkFrame(self, fg_color=AppTheme.COLOR_CARD, border_color=AppTheme.COLOR_BORDER, border_width=1)
        selector_card.grid(row=0, column=0, sticky="ew", padx=0, pady=(0, 10))
        
        lbl_prompt = ctk.CTkLabel(selector_card, text="Select Meeting to Chat With: ", font=AppTheme.FONT_BODY_BOLD, text_color=AppTheme.COLOR_TEXT)
        lbl_prompt.pack(side="left", padx=(15, 5), pady=12)
        
        self.dropdown_meetings = ctk.CTkOptionMenu(
            selector_card, values=["No meetings available"],
            font=AppTheme.FONT_BODY, command=self._on_meeting_selected
        )
        self.dropdown_meetings.pack(side="left", fill="x", expand=True, padx=(5, 15), pady=12)

    def _build_chat_display(self):
        """Constructs scrollable text box containing conversations."""
        chat_card = ctk.CTkFrame(self, fg_color=AppTheme.COLOR_CARD, border_color=AppTheme.COLOR_BORDER, border_width=1)
        chat_card.grid(row=1, column=0, sticky="nsew", padx=0, pady=(0, 10))
        chat_card.grid_columnconfigure(0, weight=1)
        chat_card.grid_rowconfigure(0, weight=1)
        
        self.txt_chat = ctk.CTkTextbox(chat_card, font=AppTheme.FONT_BODY, wrap="word", border_width=0)
        self.txt_chat.grid(row=0, column=0, sticky="nsew", padx=15, pady=15)
        self.txt_chat.configure(state="disabled")
        
        self._write_system_message("Welcome to AI Chat! Select a meeting above and ask questions like:\n- 'What decisions were made?'\n- 'What are the deadlines for Bob?'\n- 'What did we talk about in the first 5 minutes?'")

    def _build_input_bar(self):
        """Constructs question input box and send button."""
        input_card = ctk.CTkFrame(self, fg_color=AppTheme.COLOR_CARD, border_color=AppTheme.COLOR_BORDER, border_width=1)
        input_card.grid(row=2, column=0, sticky="ew", padx=0, pady=0)
        
        self.ent_question = ctk.CTkEntry(input_card, placeholder_text="Type your question about the selected meeting...", font=AppTheme.FONT_BODY)
        self.ent_question.pack(side="left", fill="x", expand=True, padx=(15, 5), pady=12)
        self.ent_question.bind("<Return>", lambda e: self.send_question())
        
        self.btn_send = ctk.CTkButton(
            input_card, text="Send Question", font=AppTheme.FONT_BODY_BOLD,
            fg_color=AppTheme.COLOR_ACCENT, hover_color=AppTheme.COLOR_ACCENT_HOVER,
            command=self.send_question, width=100
        )
        self.btn_send.pack(side="right", padx=(5, 15), pady=12)

    def refresh_meetings_dropdown(self):
        """Updates the options list with matching titles from database files."""
        self.meetings_list = self.db.get_all_meetings()
        if not self.meetings_list:
            self.dropdown_meetings.configure(values=["No meetings available"])
            self.dropdown_meetings.set("No meetings available")
            self.selected_meeting_id = None
            return
            
        options = [f"{m['title']} ({m['date']})" for m in self.meetings_list]
        self.dropdown_meetings.configure(values=options)
        
        # Set to first option by default
        self.dropdown_meetings.set(options[0])
        self.selected_meeting_id = self.meetings_list[0]["id"]

    def _on_meeting_selected(self, choice: str):
        """Triggers selector checks when dropdown changes."""
        if not self.meetings_list or choice == "No meetings available":
            self.selected_meeting_id = None
            return
            
        idx = self.dropdown_meetings.cget("values").index(choice)
        self.selected_meeting_id = self.meetings_list[idx]["id"]
        
        # Clear chat for new context
        self.txt_chat.configure(state="normal")
        self.txt_chat.delete("1.0", tk.END)
        self.txt_chat.configure(state="disabled")
        
        self._write_system_message(f"Switched context to meeting: '{self.meetings_list[idx]['title']}'. How can I help you?")

    def _write_system_message(self, message: str):
        """Appends system/assistant instructions to conversation window."""
        self.txt_chat.configure(state="normal")
        self.txt_chat.insert(tk.END, f"📢 System:\n{message}\n\n" + "-"*60 + "\n\n")
        self.txt_chat.see(tk.END)
        self.txt_chat.configure(state="disabled")

    def send_question(self):
        """Dispatches question strings, displays them in chat, and runs the Q&A thread."""
        query = self.ent_question.get().strip()
        if not query:
            return
            
        if not self.selected_meeting_id:
            self._write_system_message("Please record a meeting or select an existing meeting from the dropdown menu first.")
            return
            
        # Display user question
        self.txt_chat.configure(state="normal")
        self.txt_chat.insert(tk.END, f"👤 You:\n{query}\n\n")
        self.txt_chat.see(tk.END)
        self.txt_chat.configure(state="disabled")
        
        # Clear entry and disable buttons while processing
        self.ent_question.delete(0, tk.END)
        self.btn_send.configure(state="disabled")
        self.ent_question.configure(state="disabled")
        
        # Spawn thread for OpenAI/RAG execution to keep UI running smooth
        threading.Thread(
            target=self._process_qa_thread,
            args=(self.selected_meeting_id, query),
            name="QAProcessingThread",
            daemon=True
        ).start()

    def _process_qa_thread(self, meeting_id: str, query: str):
        """Executes vector retrieval + LLM prompts in background, and posts back results."""
        try:
            logger.info("Executing Q&A query in background: %s", query)
            response = self.chat_engine.answer_question(meeting_id, query)
            
            # Post back response on main loop
            self.after(0, lambda: self._render_qa_response(response))
        except Exception as e:
            logger.error("Error in background QA: %s", e)
            self.after(0, lambda: self._render_qa_error(str(e)))

    def _render_qa_response(self, response: Dict[str, Any]):
        """Renders text answers and source segments inside the text container."""
        self.txt_chat.configure(state="normal")
        
        answer = response.get("answer", "No answer generated.")
        sources = response.get("sources", [])
        
        # Insert Answer
        self.txt_chat.insert(tk.END, f"🤖 Assistant:\n{answer}\n\n")
        
        # Insert Sources
        if sources:
            self.txt_chat.insert(tk.END, "🔍 Citations/Sources:\n")
            for idx, src in enumerate(sources):
                m = int(src.get("start_time", 0.0) // 60)
                s = int(src.get("start_time", 0.0) % 60)
                timestamp = f"[{m:02d}:{s:02d}]"
                score = src.get("score", 1.0)
                self.txt_chat.insert(tk.END, f"  [{idx+1}] {timestamp} {src.get('speaker', 'Speaker')}: \"{src.get('text', '')}\" (Relevance: {score*100:.1f}%)\n")
            self.txt_chat.insert(tk.END, "\n")
            
        self.txt_chat.insert(tk.END, "-"*60 + "\n\n")
        self.txt_chat.see(tk.END)
        self.txt_chat.configure(state="disabled")
        
        # Re-enable inputs
        self.btn_send.configure(state="normal")
        self.ent_question.configure(state="normal")
        self.ent_question.focus()

    def _render_qa_error(self, err_msg: str):
        """Draws error notices if QA thread crashes."""
        self.txt_chat.configure(state="normal")
        self.txt_chat.insert(tk.END, f"❌ Error:\nFailed to retrieve answer: {err_msg}\n\n" + "-"*60 + "\n\n")
        self.txt_chat.see(tk.END)
        self.txt_chat.configure(state="disabled")
        
        self.btn_send.configure(state="normal")
        self.ent_question.configure(state="normal")
