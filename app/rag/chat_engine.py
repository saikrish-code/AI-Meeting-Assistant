import os
from typing import List, Dict, Any, Optional
from openai import OpenAI
from app.config import settings
from app.rag.vector_store import VectorStore

logger = settings.setup_logger("chat_engine", settings.LOG_LEVEL)

class ChatEngine:
    """Answers user queries about meetings by fetching context from the VectorStore and querying OpenAI GPT or falling back offline."""
    
    def __init__(self, vector_store: VectorStore, api_key: str = settings.OPENAI_API_KEY):
        self.vector_store = vector_store
        self.api_key = api_key
        self.client: Optional[OpenAI] = None
        
        if self.api_key:
            try:
                self.client = OpenAI(api_key=self.api_key)
                logger.info("Chat OpenAI client initialized successfully.")
            except Exception as e:
                logger.error("Failed to initialize Chat OpenAI client: %s", e)

    def answer_question(self, meeting_id: str, query: str) -> Dict[str, Any]:
        """Queries the vector database for meeting details and generates an answer using LLM or offline heuristics."""
        # 1. Fetch relevant segments from vector store
        context_segments = self.vector_store.search(meeting_id, query, top_k=5)
        
        if not context_segments:
            return {
                "answer": "I couldn't find any relevant discussion regarding this query in the meeting history.",
                "sources": []
            }
            
        # 2. Build prompt context block
        context_entries = []
        for idx, seg in enumerate(context_segments):
            speaker = seg.get("speaker", "Unknown Speaker")
            text = seg.get("text", "")
            start = seg.get("start_time", 0.0)
            
            minutes = int(start // 60)
            seconds = int(start % 60)
            timestamp = f"[{minutes:02d}:{seconds:02d}]"
            
            context_entries.append(f"Source {idx+1} {timestamp} {speaker}: {text}")
            
        context_block = "\n".join(context_entries)
        
        # 3. Call OpenAI Chat API if available
        if self.client:
            try:
                logger.info("Requesting Q&A response from OpenAI...")
                prompt = (
                    "You are an intelligent meeting assistant. Answer the user's question about the meeting using the provided transcript context snippets.\n"
                    "If the answer cannot be found in the context, state that you cannot find it in the transcript, but give any close details if available.\n"
                    "Keep your answer professional, clear, and concise. Reference speaker names and timestamps (e.g. [04:32]) in your response.\n\n"
                    f"Context Snippets:\n{context_block}\n\n"
                    f"Question: {query}\n\n"
                    "Answer:"
                )
                
                response = self.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "You are a helpful meeting summarizer and Q&A assistant."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3
                )
                
                answer = response.choices[0].message.content.strip()
                logger.info("Q&A response generated successfully from OpenAI.")
                return {
                    "answer": answer,
                    "sources": context_segments
                }
            except Exception as e:
                logger.error("OpenAI Q&A failed: %s. Falling back to rule-based answering.", e)
                
        # 4. Fallback offline heuristic QA generator
        return self._generate_offline_qa(query, context_segments)

    def _generate_offline_qa(self, query: str, segments: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Provides a direct keyword-matching citation response in offline mode."""
        logger.info("Running offline Q&A fallback engine.")
        
        top_segment = segments[0]
        speaker = top_segment.get("speaker", "Host")
        text = top_segment.get("text", "")
        start = top_segment.get("start_time", 0.0)
        
        minutes = int(start // 60)
        seconds = int(start % 60)
        timestamp = f"{minutes:02d}:{seconds:02d}"
        
        answer = (
            f"**[Offline Mode]** Based on the most relevant transcription segment:\n\n"
            f"At **{timestamp}**, **{speaker}** said: \"_{text}_\"\n\n"
            f"More details can be found by examining other sources listed below."
        )
        
        return {
            "answer": answer,
            "sources": segments
        }
