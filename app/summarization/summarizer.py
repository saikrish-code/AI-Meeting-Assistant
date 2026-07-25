import os
import json
import re
from typing import List, Dict, Any, Optional
from openai import OpenAI
from app.config import settings

logger = settings.setup_logger("summarizer", settings.LOG_LEVEL)

class AISummarizer:
    """Generates real-time meeting summaries, structured action items, and final minutes using OpenAI GPT or offline fallbacks."""
    
    def __init__(self, api_key: str = settings.OPENAI_API_KEY):
        self.api_key = api_key
        self.client: Optional[OpenAI] = None
        
        if self.api_key:
            try:
                self.client = OpenAI(api_key=self.api_key)
                logger.info("OpenAI client initialized successfully.")
            except Exception as e:
                logger.error("Failed to initialize OpenAI client: %s", e)

    def _assemble_transcript_text(self, segments: List[Dict[str, Any]]) -> str:
        """Helper to format transcript segments as speaker-labeled text lines."""
        lines = []
        for s in segments:
            speaker = s.get("speaker", "Unknown Speaker")
            text = s.get("text", "")
            start = s.get("start_time", 0.0)
            
            # format timestamps as HH:MM:SS or MM:SS
            minutes = int(start // 60)
            seconds = int(start % 60)
            timestamp = f"[{minutes:02d}:{seconds:02d}]"
            
            lines.append(f"{timestamp} {speaker}: {text}")
        return "\n".join(lines)

    def generate_live_summary(self, segments: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generates a structured live summary of the meeting so far."""
        if not segments:
            return {
                "summary": "No discussion recorded yet.",
                "key_discussion": [],
                "decisions": [],
                "action_items": [],
                "risks": [],
                "questions": [],
                "pending_topics": []
            }
            
        transcript_text = self._assemble_transcript_text(segments)
        
        # If API client is available, call OpenAI GPT-4o-mini
        if self.client:
            try:
                logger.info("Requesting live summary from OpenAI...")
                prompt = (
                    "You are an expert executive assistant. Analyze the following meeting transcript segment and generate a live, structured summary in JSON format.\n"
                    "The JSON must have the following keys:\n"
                    "1. 'summary': A concise 2-3 sentence overview of the discussion so far.\n"
                    "2. 'key_discussion': A list of the key points/topics discussed.\n"
                    "3. 'decisions': A list of objects, each containing 'decision_text' and 'speaker' (who decided or approved it).\n"
                    "4. 'action_items': A list of objects, each containing 'speaker' (assigned person), 'task' (detailed action), 'deadline' (extracted deadline or 'N/A'), 'priority' ('High', 'Medium', or 'Low'), 'status' ('Pending').\n"
                    "5. 'risks': A list of potential risks, blockers, or issues identified.\n"
                    "6. 'questions': A list of outstanding questions raised during the meeting.\n"
                    "7. 'pending_topics': A list of topics deferred for later discussion.\n\n"
                    f"Transcript:\n{transcript_text}\n\n"
                    "Provide ONLY the raw JSON output. Do not include markdown code block syntax (like ```json) or any other text before/after the JSON."
                )
                
                response = self.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "You output only valid JSON."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.2
                )
                
                content = response.choices[0].message.content.strip()
                # Clean up any potential markdown wraps
                if content.startswith("```"):
                    content = re.sub(r"^```(?:json)?\n", "", content)
                    content = re.sub(r"\n```$", "", content)
                    
                data = json.loads(content)
                logger.info("Live summary generated successfully via OpenAI.")
                return data
            except Exception as e:
                logger.error("OpenAI live summary failed: %s. Falling back to local summarizer.", e)
                
        # Rule-based offline fallback
        return self._generate_offline_summary(segments)

    def generate_final_minutes(self, segments: List[Dict[str, Any]], title: str, date_str: str) -> Dict[str, Any]:
        """Generates comprehensive, professional meeting minutes."""
        if not segments:
            return {
                "executive_summary": "No discussion recorded.",
                "participants": [],
                "agenda": "Not specified",
                "discussion": [],
                "decisions": [],
                "action_items": [],
                "risks": [],
                "follow_ups": []
            }
            
        transcript_text = self._assemble_transcript_text(segments)
        
        # Get distinct speakers
        speakers = list(set([s.get("speaker", "Unknown Speaker") for s in segments if s.get("speaker")]))
        
        if self.client:
            try:
                logger.info("Requesting final meeting minutes from OpenAI...")
                prompt = (
                    f"You are a professional scribe. Generate formal meeting minutes for '{title}' on {date_str} based on the transcript below.\n"
                    "Respond with a JSON object containing the following keys:\n"
                    "1. 'executive_summary': A high-quality executive summary of the entire meeting.\n"
                    "2. 'participants': A list of distinct participant names present in the transcript.\n"
                    "3. 'agenda': The inferred or explicitly stated agenda of the meeting.\n"
                    "4. 'discussion': A list of key narrative paragraphs outlining what was discussed, ordered logically.\n"
                    "5. 'decisions': A list of objects, each containing 'decision_text' and 'speaker'.\n"
                    "6. 'action_items': A list of objects, each containing 'speaker' (assigned person), 'task', 'deadline' (date, weekday, or 'N/A'), 'priority' ('High', 'Medium', 'Low'), 'status' ('Pending').\n"
                    "7. 'risks': A list of challenges, blockages, or risks discussed.\n"
                    "8. 'follow_ups': A list of next steps, scheduled follow-up meetings, or deferred issues.\n\n"
                    f"Transcript:\n{transcript_text}\n\n"
                    "Provide ONLY the raw JSON output. Do not wrap in markdown or backticks."
                )
                
                response = self.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "You output only valid JSON."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3
                )
                
                content = response.choices[0].message.content.strip()
                if content.startswith("```"):
                    content = re.sub(r"^```(?:json)?\n", "", content)
                    content = re.sub(r"\n```$", "", content)
                    
                data = json.loads(content)
                logger.info("Meeting minutes generated successfully via OpenAI.")
                return data
            except Exception as e:
                logger.error("OpenAI minutes generation failed: %s. Falling back to local minutes.", e)
                
        # Offline minutes fallback
        offline_summary = self._generate_offline_summary(segments)
        return {
            "executive_summary": offline_summary["summary"],
            "participants": speakers,
            "agenda": "General discussion based on transcript contents.",
            "discussion": offline_summary["key_discussion"],
            "decisions": offline_summary["decisions"],
            "action_items": offline_summary["action_items"],
            "risks": offline_summary["risks"],
            "follow_ups": offline_summary["pending_topics"]
        }

    def _generate_offline_summary(self, segments: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Rule-based pattern matching fallback to extract items without internet access."""
        logger.info("Running rule-based offline summary fallback.")
        
        summary_sentences = []
        key_discussion = []
        decisions = []
        action_items = []
        risks = []
        questions = []
        pending_topics = []
        
        # Keywords lists
        decision_patterns = [r"\bdecid(ed|e|ing)\b", r"\bagreed?\b", r"\bapproved?\b", r"\bwe will go with\b", r"\bsettled\b"]
        action_patterns = [
            r"\b(i|we|you|he|she|they|who)\s+(will|must|should|ought\s+to|have\s+to|need\s+to)\s+([\w\s]{5,50})",
            r"\baction\s+item\b", r"\btodo\b", r"\bassign(ed)?\s+to\b"
        ]
        risk_patterns = [r"\brisk\b", r"\bblocker\b", r"\bissue\b", r"\bconcern\b", r"\bproblem\b", r"\bdelay\b", r"\bwarning\b"]
        question_patterns = [r"\?", r"\bhow\s+do\s+we\b", r"\bwhat\s+about\b", r"\bcan\s+someone\b"]
        pending_patterns = [r"\bdefer\b", r"\blater\b", r"\bpostpone\b", r"\bnext\s+time\b", r"\bpending\b"]
        
        # Select first 2 sentences of text as summary
        text_pool = [s.get("text", "") for s in segments if len(s.get("text", "")) > 15]
        if text_pool:
            summary_sentences = text_pool[:2]
            
        summary_text = " ".join(summary_sentences) if summary_sentences else "No significant speech transcribed."
        if len(summary_text) > 150:
            summary_text = summary_text[:147] + "..."
            
        for s in segments:
            text = s.get("text", "")
            speaker = s.get("speaker", "Unknown Speaker")
            
            # Key points - just pick longer segments
            if len(text) > 40 and len(key_discussion) < 6:
                key_discussion.append(f"{speaker} discussed: {text}")
                
            # Decisions
            if any(re.search(pat, text, re.IGNORECASE) for pat in decision_patterns):
                decisions.append({
                    "decision_text": text,
                    "speaker": speaker
                })
                
            # Action items
            for pat in action_patterns:
                match = re.search(pat, text, re.IGNORECASE)
                if match:
                    # Try to extract the task description
                    task = text
                    # Simple deadline checker
                    deadline = "N/A"
                    if "by friday" in text.lower(): deadline = "Friday"
                    elif "by monday" in text.lower(): deadline = "Monday"
                    elif "next week" in text.lower(): deadline = "Next Week"
                    elif "tomorrow" in text.lower(): deadline = "Tomorrow"
                    
                    priority = "High" if "urgent" in text.lower() or "asap" in text.lower() else "Medium"
                    
                    action_items.append({
                        "speaker": speaker,
                        "task": task,
                        "deadline": deadline,
                        "priority": priority,
                        "status": "Pending"
                    })
                    break
                    
            # Risks
            if any(re.search(pat, text, re.IGNORECASE) for pat in risk_patterns):
                risks.append(f"{speaker} raised concern: '{text}'")
                
            # Questions
            if any(re.search(pat, text, re.IGNORECASE) for pat in question_patterns):
                questions.append(text)
                
            # Pending
            if any(re.search(pat, text, re.IGNORECASE) for pat in pending_patterns):
                pending_topics.append(text)
                
        # Limit lists length for clean response
        return {
            "summary": summary_text,
            "key_discussion": key_discussion[:5],
            "decisions": decisions[:5],
            "action_items": action_items[:5],
            "risks": risks[:5],
            "questions": questions[:5],
            "pending_topics": pending_topics[:5]
        }
