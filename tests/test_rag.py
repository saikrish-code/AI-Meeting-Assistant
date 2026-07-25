import os
import sys

# Ensure workspace root is in sys.path for importing app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import settings
from app.rag.vector_store import VectorStore
from app.rag.chat_engine import ChatEngine

def test_rag_module():
    print("=== Testing RAG Search & Chat Module ===")
    
    # Use temporary folders for test DB and chroma files
    test_chroma_dir = "meetings/test_chroma_db"
    
    # 1. Initialize Vector Store
    vector_store = VectorStore(persist_dir=test_chroma_dir)
    
    meeting_id = "test_meeting_rag"
    mock_segments = [
        {"speaker": "Alice", "text": "We need to discuss the project budget which is limited to fifty thousand dollars.", "start_time": 10.0, "end_time": 15.0},
        {"speaker": "Bob", "text": "I will deliver the frontend components by Friday.", "start_time": 20.0, "end_time": 25.0},
        {"speaker": "Charlie", "text": "The database schema has index optimizations that will speed up search times.", "start_time": 30.0, "end_time": 35.0}
    ]
    
    # 2. Add segments
    print("Adding segments to vector database...")
    success = vector_store.add_segments(meeting_id, mock_segments)
    if not success:
        print("ERROR: Failed to add segments to vector store.")
        return False
        
    # 3. Test Search
    print("\nTesting Semantic Search...")
    query = "database optimizations and speed"
    results = vector_store.search(meeting_id, query, top_k=2)
    
    print(f"Query: '{query}'")
    print(f"Results Found: {len(results)}")
    for r in results:
        print(f"  Score: {r['score']:.4f} | [{r['start_time']:.1f}s] {r['speaker']}: '{r['text']}'")
        
    assert len(results) > 0, "No search results returned!"
    # The top result should be Charlie's segment (since it contains database and optimizations)
    assert results[0]['speaker'] == "Charlie" or "database" in results[0]['text'].lower(), "Semantic mapping failed!"
    
    # 4. Test Chat Engine
    print("\nTesting Q&A Chat Engine...")
    chat_engine = ChatEngine(vector_store=vector_store)
    
    question = "What is the project budget?"
    qa_res = chat_engine.answer_question(meeting_id, question)
    
    print(f"Question: '{question}'")
    print(f"Answer: {qa_res['answer']}")
    print(f"Sources Used: {len(qa_res['sources'])}")
    
    assert "answer" in qa_res, "Chat answer missing!"
    assert len(qa_res['sources']) > 0, "Chat sources missing!"
    
    # 5. Clean up vectors
    print("\nCleaning up vector store records...")
    vector_store.clear_meeting(meeting_id)
    
    print("=== RAG Module Test Passed Successfully ===")
    return True

if __name__ == "__main__":
    test_rag_module()
