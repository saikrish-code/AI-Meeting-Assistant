import os
import sqlite3
import json
from typing import List, Dict, Any, Optional
from app.config import settings

logger = settings.setup_logger("db_manager", settings.LOG_LEVEL)

class DatabaseManager:
    """Manages the SQLite database for storing meeting history, transcripts, action items, and decisions."""
    
    def __init__(self, db_path: str = settings.DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Returns a connection to the database. Sets row_factory to sqlite3.Row for dictionary-like access."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Initializes database tables if they do not exist."""
        logger.info("Initializing database at: %s", self.db_path)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Enable Foreign Keys
            cursor.execute("PRAGMA foreign_keys = ON;")
            
            # Create Meetings table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS meetings (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    date TEXT NOT NULL,
                    duration_seconds INTEGER DEFAULT 0,
                    audio_path TEXT,
                    transcript_path TEXT,
                    pdf_path TEXT,
                    docx_path TEXT,
                    summary TEXT,
                    agenda TEXT,
                    participants TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            
            # Create Transcript Segments table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS transcript_segments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    meeting_id TEXT NOT NULL,
                    speaker TEXT DEFAULT 'Unknown Speaker',
                    text TEXT NOT NULL,
                    start_time REAL NOT NULL,
                    end_time REAL NOT NULL,
                    FOREIGN KEY (meeting_id) REFERENCES meetings (id) ON DELETE CASCADE
                );
            """)
            
            # Create Action Items table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS action_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    meeting_id TEXT NOT NULL,
                    speaker TEXT,
                    task TEXT NOT NULL,
                    deadline TEXT,
                    priority TEXT DEFAULT 'Medium',
                    status TEXT DEFAULT 'Pending',
                    FOREIGN KEY (meeting_id) REFERENCES meetings (id) ON DELETE CASCADE
                );
            """)
            
            # Create Decisions table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    meeting_id TEXT NOT NULL,
                    speaker TEXT,
                    decision_text TEXT NOT NULL,
                    FOREIGN KEY (meeting_id) REFERENCES meetings (id) ON DELETE CASCADE
                );
            """)
            
            conn.commit()
        logger.info("Database tables initialized successfully.")

    def create_meeting(self, meeting_id: str, title: str, date_str: str, 
                       audio_path: str = None, transcript_path: str = None,
                       pdf_path: str = None, docx_path: str = None,
                       summary: str = None, agenda: str = None, 
                       participants: List[str] = None) -> bool:
        """Inserts a new meeting record or updates an existing one."""
        participants_str = json.dumps(participants) if participants else "[]"
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO meetings (id, title, date, audio_path, transcript_path, pdf_path, docx_path, summary, agenda, participants)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        title = excluded.title,
                        date = excluded.date,
                        audio_path = COALESCE(excluded.audio_path, meetings.audio_path),
                        transcript_path = COALESCE(excluded.transcript_path, meetings.transcript_path),
                        pdf_path = COALESCE(excluded.pdf_path, meetings.pdf_path),
                        docx_path = COALESCE(excluded.docx_path, meetings.docx_path),
                        summary = COALESCE(excluded.summary, meetings.summary),
                        agenda = COALESCE(excluded.agenda, meetings.agenda),
                        participants = COALESCE(excluded.participants, meetings.participants)
                """, (meeting_id, title, date_str, audio_path, transcript_path, pdf_path, docx_path, summary, agenda, participants_str))
                conn.commit()
            return True
        except Exception as e:
            logger.error("Error creating/updating meeting %s: %s", meeting_id, e, exc_info=True)
            return False

    def update_meeting_metadata(self, meeting_id: str, duration_seconds: int = None, 
                                 summary: str = None, agenda: str = None, 
                                 participants: List[str] = None, pdf_path: str = None,
                                 docx_path: str = None) -> bool:
        """Updates specific metadata fields for a meeting."""
        fields = []
        params = []
        if duration_seconds is not None:
            fields.append("duration_seconds = ?")
            params.append(duration_seconds)
        if summary is not None:
            fields.append("summary = ?")
            params.append(summary)
        if agenda is not None:
            fields.append("agenda = ?")
            params.append(agenda)
        if participants is not None:
            fields.append("participants = ?")
            params.append(json.dumps(participants))
        if pdf_path is not None:
            fields.append("pdf_path = ?")
            params.append(pdf_path)
        if docx_path is not None:
            fields.append("docx_path = ?")
            params.append(docx_path)
            
        if not fields:
            return True
            
        params.append(meeting_id)
        sql = f"UPDATE meetings SET {', '.join(fields)} WHERE id = ?"
        
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(sql, params)
                conn.commit()
            return True
        except Exception as e:
            logger.error("Error updating meeting metadata for %s: %s", meeting_id, e, exc_info=True)
            return False

    def add_transcript_segments(self, meeting_id: str, segments: List[Dict[str, Any]]) -> bool:
        """Inserts transcript segments for a meeting. Clears existing ones first to avoid duplicates."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                # Clear existing segments for this meeting
                cursor.execute("DELETE FROM transcript_segments WHERE meeting_id = ?", (meeting_id,))
                
                # Bulk insert
                cursor.executemany("""
                    INSERT INTO transcript_segments (meeting_id, speaker, text, start_time, end_time)
                    VALUES (?, ?, ?, ?, ?)
                """, [(meeting_id, s.get("speaker", "Unknown Speaker"), s.get("text", ""), s.get("start_time", 0.0), s.get("end_time", 0.0)) for s in segments])
                
                conn.commit()
            return True
        except Exception as e:
            logger.error("Error adding transcript segments for meeting %s: %s", meeting_id, e, exc_info=True)
            return False

    def add_action_items(self, meeting_id: str, action_items: List[Dict[str, Any]]) -> bool:
        """Inserts action items for a meeting. Clears existing ones first to avoid duplicates."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM action_items WHERE meeting_id = ?", (meeting_id,))
                
                cursor.executemany("""
                    INSERT INTO action_items (meeting_id, speaker, task, deadline, priority, status)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, [(meeting_id, item.get("speaker", "Unassigned"), item.get("task", ""), item.get("deadline", "N/A"), item.get("priority", "Medium"), item.get("status", "Pending")) for item in action_items])
                
                conn.commit()
            return True
        except Exception as e:
            logger.error("Error adding action items for meeting %s: %s", meeting_id, e, exc_info=True)
            return False

    def add_decisions(self, meeting_id: str, decisions: List[Dict[str, Any]]) -> bool:
        """Inserts decisions for a meeting. Clears existing ones first to avoid duplicates."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM decisions WHERE meeting_id = ?", (meeting_id,))
                
                cursor.executemany("""
                    INSERT INTO decisions (meeting_id, speaker, decision_text)
                    VALUES (?, ?, ?)
                """, [(meeting_id, dec.get("speaker", "N/A"), dec.get("decision_text", "")) for dec in decisions])
                
                conn.commit()
            return True
        except Exception as e:
            logger.error("Error adding decisions for meeting %s: %s", meeting_id, e, exc_info=True)
            return False

    def get_meeting(self, meeting_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single meeting record with all its associated transcripts, action items, and decisions."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Fetch meeting
                cursor.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,))
                row = cursor.fetchone()
                if not row:
                    return None
                
                meeting = dict(row)
                meeting["participants"] = json.loads(meeting.get("participants", "[]"))
                
                # Fetch transcript segments
                cursor.execute("SELECT speaker, text, start_time, end_time FROM transcript_segments WHERE meeting_id = ? ORDER BY start_time ASC", (meeting_id,))
                meeting["transcript"] = [dict(r) for r in cursor.fetchall()]
                
                # Fetch action items
                cursor.execute("SELECT speaker, task, deadline, priority, status FROM action_items WHERE meeting_id = ?", (meeting_id,))
                meeting["action_items"] = [dict(r) for r in cursor.fetchall()]
                
                # Fetch decisions
                cursor.execute("SELECT speaker, decision_text FROM decisions WHERE meeting_id = ?", (meeting_id,))
                meeting["decisions"] = [dict(r) for r in cursor.fetchall()]
                
                return meeting
        except Exception as e:
            logger.error("Error retrieving meeting %s: %s", meeting_id, e, exc_info=True)
            return None

    def get_all_meetings(self) -> List[Dict[str, Any]]:
        """Retrieves summary info of all meetings from the database sorted by date descending."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT id, title, date, duration_seconds, audio_path, pdf_path, docx_path, summary FROM meetings ORDER BY date DESC")
                return [dict(r) for r in cursor.fetchall()]
        except Exception as e:
            logger.error("Error fetching all meetings: %s", e, exc_info=True)
            return []

    def search_meetings(self, query: str) -> List[Dict[str, Any]]:
        """Searches meetings whose titles, transcript, actions, or decisions match the keyword query."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                # Find meetings by checking title, summary, transcripts, actions, or decisions
                cursor.execute("""
                    SELECT DISTINCT m.id, m.title, m.date, m.duration_seconds, m.summary 
                    FROM meetings m
                    LEFT JOIN transcript_segments t ON m.id = t.meeting_id
                    LEFT JOIN action_items a ON m.id = a.meeting_id
                    LEFT JOIN decisions d ON m.id = d.meeting_id
                    WHERE m.title LIKE ? OR m.summary LIKE ? OR t.text LIKE ? OR a.task LIKE ? OR d.decision_text LIKE ?
                    ORDER BY m.date DESC
                """, (f"%{query}%", f"%{query}%", f"%{query}%", f"%{query}%", f"%{query}%"))
                return [dict(r) for r in cursor.fetchall()]
        except Exception as e:
            logger.error("Error searching meetings with query '%s': %s", query, e, exc_info=True)
            return []

    def delete_meeting(self, meeting_id: str) -> bool:
        """Deletes a meeting and all cascades (transcripts, action items, decisions) due to SQLite constraints."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM meetings WHERE id = ?", (meeting_id,))
                conn.commit()
            logger.info("Deleted meeting %s from database.", meeting_id)
            return True
        except Exception as e:
            logger.error("Error deleting meeting %s: %s", meeting_id, e, exc_info=True)
            return False
