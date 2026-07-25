import os
import json
import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from app.config import settings

logger = settings.setup_logger("vector_store", settings.LOG_LEVEL)

# Try importing dependencies and handle fallbacks
try:
    from sentence_transformers import SentenceTransformer
    HAS_SENTENCE_TRANSFORMERS = True
except ImportError:
    HAS_SENTENCE_TRANSFORMERS = False
    logger.warning("sentence-transformers not installed. RAG search will use keyword fallback.")

try:
    import chromadb
    HAS_CHROMADB = True
except ImportError:
    HAS_CHROMADB = False
    logger.warning("chromadb not installed. Vector store will fall back to local SQLite/NumPy implementation.")


class VectorStore:
    """Manages text embeddings and vector search. Integrates ChromaDB or falls back to SQLite+NumPy."""
    
    def __init__(self, persist_dir: str = os.path.join(settings.MEETINGS_DIR, "chroma_db")):
        self.persist_dir = persist_dir
        self.embedding_model: Optional[Any] = None
        self.chroma_client: Optional[Any] = None
        self.chroma_collection: Optional[Any] = None
        
        # Initialize embedding model if available
        if HAS_SENTENCE_TRANSFORMERS:
            try:
                # Load locally, downloading to models/ if needed
                logger.info("Loading SentenceTransformer model 'all-MiniLM-L6-v2'...")
                self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2', cache_folder=settings.MODELS_DIR)
                logger.info("SentenceTransformer loaded successfully.")
            except Exception as e:
                logger.error("Failed to load SentenceTransformer: %s", e)
                self.embedding_model = None
                
        # Initialize Vector Database
        if HAS_CHROMADB:
            try:
                logger.info("Initializing ChromaDB persistent client at: %s", self.persist_dir)
                os.makedirs(self.persist_dir, exist_ok=True)
                self.chroma_client = chromadb.PersistentClient(path=self.persist_dir)
                self.chroma_collection = self.chroma_client.get_or_create_collection(
                    name="meeting_transcripts"
                )
                logger.info("ChromaDB initialized successfully.")
            except Exception as e:
                logger.error("Failed to initialize ChromaDB: %s. Using SQLite fallback.", e)
                self.chroma_client = None
                
        if not self.chroma_client:
            self._init_sqlite_fallback()

    def _init_sqlite_fallback(self):
        """Initializes a local SQLite table in the meetings database for custom vector storage."""
        logger.info("Initializing SQLite vector storage fallback.")
        import sqlite3
        conn = sqlite3.connect(settings.DB_PATH)
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS vector_fallback (
                    id TEXT PRIMARY KEY,
                    meeting_id TEXT,
                    speaker TEXT,
                    text TEXT,
                    start_time REAL,
                    end_time REAL,
                    embedding TEXT
                )
            """)
        conn.close()

    def _get_embedding(self, text: str) -> np.ndarray:
        """Helper to generate dense embedding vector. Returns zero array if model is unavailable."""
        if self.embedding_model:
            try:
                return self.embedding_model.encode(text, convert_to_numpy=True)
            except Exception as e:
                logger.error("Failed to generate embedding: %s", e)
                
        # Keyword-based TF-IDF proxy/mock if sentence-transformers is missing
        # Generate pseudo-embedding from simple hash of words for basic matching
        logger.warning("Using mock embedding generator.")
        hash_dims = 384  # Dimension matches all-MiniLM-L6-v2
        emb = np.zeros(hash_dims, dtype=np.float32)
        words = text.lower().split()
        if words:
            for w in words:
                idx = abs(hash(w)) % hash_dims
                emb[idx] += 1.0
            norm = np.linalg.norm(emb)
            if norm > 0:
                emb /= norm
        return emb

    def add_segments(self, meeting_id: str, segments: List[Dict[str, Any]]) -> bool:
        """Generates embeddings and adds transcript segments to the vector database."""
        if not segments:
            return True
            
        logger.info("Adding %d segments for meeting %s to vector store.", len(segments), meeting_id)
        
        try:
            # 1. Prepare vectors
            ids = [f"{meeting_id}_{i}" for i in range(len(segments))]
            documents = [s.get("text", "") for s in segments]
            metadatas = [{
                "meeting_id": meeting_id,
                "speaker": s.get("speaker", "Unknown Speaker"),
                "start_time": float(s.get("start_time", 0.0)),
                "end_time": float(s.get("end_time", 0.0))
            } for s in segments]
            
            # Generate float lists for embeddings
            embeddings = [self._get_embedding(doc).tolist() for doc in documents]
            
            # 2. Store using active collection
            if self.chroma_collection:
                # Add to ChromaDB
                self.chroma_collection.add(
                    ids=ids,
                    embeddings=embeddings,
                    metadatas=metadatas,
                    documents=documents
                )
                logger.info("Segments successfully stored in ChromaDB.")
            else:
                # Store in SQLite Fallback table
                import sqlite3
                conn = sqlite3.connect(settings.DB_PATH)
                with conn:
                    # Clean old entries
                    conn.execute("DELETE FROM vector_fallback WHERE meeting_id = ?", (meeting_id,))
                    
                    conn.executemany("""
                        INSERT INTO vector_fallback (id, meeting_id, speaker, text, start_time, end_time, embedding)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, [
                        (ids[i], meeting_id, metadatas[i]["speaker"], documents[i], 
                         metadatas[i]["start_time"], metadatas[i]["end_time"], json.dumps(embeddings[i]))
                        for i in range(len(segments))
                    ])
                conn.close()
                logger.info("Segments successfully stored in SQLite fallback vector store.")
            return True
        except Exception as e:
            logger.error("Error adding segments to vector store: %s", e, exc_info=True)
            return False

    def search(self, meeting_id: str, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Queries the vector store for transcripts relevant to the query inside a specific meeting."""
        logger.info("Searching vector store for '%s' in meeting %s...", query, meeting_id)
        results = []
        
        try:
            query_emb = self._get_embedding(query)
            
            if self.chroma_collection:
                # Query ChromaDB with meeting metadata filter
                # Note: Chroma query syntax differs slightly by version
                query_res = self.chroma_collection.query(
                    query_embeddings=[query_emb.tolist()],
                    n_results=top_k,
                    where={"meeting_id": meeting_id}
                )
                
                if query_res and 'documents' in query_res and query_res['documents']:
                    docs = query_res['documents'][0]
                    metas = query_res['metadatas'][0]
                    distances = query_res['distances'][0] if 'distances' in query_res else [0.0]*len(docs)
                    
                    for idx, doc in enumerate(docs):
                        results.append({
                            "text": doc,
                            "speaker": metas[idx].get("speaker", "Unknown Speaker"),
                            "start_time": metas[idx].get("start_time", 0.0),
                            "end_time": metas[idx].get("end_time", 0.0),
                            "score": 1.0 / (1.0 + distances[idx])  # Normalize distance to 0-1 similarity score
                        })
            else:
                # Query SQLite fallback
                import sqlite3
                conn = sqlite3.connect(settings.DB_PATH)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT speaker, text, start_time, end_time, embedding FROM vector_fallback WHERE meeting_id = ?",
                    (meeting_id,)
                )
                rows = cursor.fetchall()
                conn.close()
                
                scored_rows = []
                for row in rows:
                    row_emb = np.array(json.loads(row["embedding"]), dtype=np.float32)
                    # Compute cosine similarity
                    dot_prod = np.dot(query_emb, row_emb)
                    norm_q = np.linalg.norm(query_emb)
                    norm_r = np.linalg.norm(row_emb)
                    sim = dot_prod / (norm_q * norm_r) if (norm_q > 0 and norm_r > 0) else 0.0
                    
                    scored_rows.append((sim, row))
                    
                # Sort descending by similarity
                scored_rows.sort(key=lambda x: x[0], reverse=True)
                
                for sim, row in scored_rows[:top_k]:
                    results.append({
                        "text": row["text"],
                        "speaker": row["speaker"],
                        "start_time": row["start_time"],
                        "end_time": row["end_time"],
                        "score": float(sim)
                    })
                    
        except Exception as e:
            logger.error("Vector search failed: %s", e, exc_info=True)
            
        logger.info("Search complete. Returned %d matches.", len(results))
        return results

    def clear_meeting(self, meeting_id: str) -> bool:
        """Deletes all vector entries corresponding to a meeting."""
        try:
            if self.chroma_collection:
                self.chroma_collection.delete(where={"meeting_id": meeting_id})
            else:
                import sqlite3
                conn = sqlite3.connect(settings.DB_PATH)
                with conn:
                    conn.execute("DELETE FROM vector_fallback WHERE meeting_id = ?", (meeting_id,))
                conn.close()
            logger.info("Cleared vectors for meeting: %s", meeting_id)
            return True
        except Exception as e:
            logger.error("Failed to clear vectors for %s: %s", meeting_id, e)
            return False
