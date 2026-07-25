import os
import sys

# Ensure workspace root is in sys.path for importing app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import settings
from app.summarization.summarizer import AISummarizer

def test_summarizer_module():
    print("=== Testing AISummarizer Module ===")
    
    # 1. Setup mock transcript
    mock_segments = [
        {"speaker": "Alice", "text": "Good morning. Today we are reviewing the Q3 project budget.", "start_time": 0.0, "end_time": 4.0},
        {"speaker": "Bob", "text": "We need to finish the dashboard frontend by Friday. I will assign that to myself.", "start_time": 5.0, "end_time": 11.0},
        {"speaker": "Charlie", "text": "I can help with backend integrations, but I am worried that the database schema changes could delay us.", "start_time": 12.0, "end_time": 19.0},
        {"speaker": "Alice", "text": "Let's decide: we will approve the database migration script. We will postpone the chat UI discussion to next week.", "start_time": 20.0, "end_time": 28.0},
        {"speaker": "Bob", "text": "Great. What about the test coverage reports? Who is taking that?", "start_time": 29.0, "end_time": 34.0}
    ]
    
    # 2. Instantiate summarizer
    # Test fallback by default (or api if settings has it)
    summarizer = AISummarizer()
    
    print("\nRunning Live Summarization...")
    live_summary = summarizer.generate_live_summary(mock_segments)
    
    print("Live Summary Results:")
    print(f"  Summary: '{live_summary.get('summary')}'")
    print(f"  Key Discussion Count: {len(live_summary.get('key_discussion', []))}")
    print(f"  Decisions Count: {len(live_summary.get('decisions', []))}")
    print(f"  Action Items Count: {len(live_summary.get('action_items', []))}")
    print(f"  Risks Count: {len(live_summary.get('risks', []))}")
    
    # Verify Schema
    assert "summary" in live_summary, "Missing 'summary' key"
    assert "key_discussion" in live_summary, "Missing 'key_discussion' key"
    assert "decisions" in live_summary, "Missing 'decisions' key"
    assert "action_items" in live_summary, "Missing 'action_items' key"
    assert "risks" in live_summary, "Missing 'risks' key"
    
    # 3. Test Action Items extraction details
    action_items = live_summary.get('action_items', [])
    if action_items:
        print("\nExtracted Action Item Sample:")
        sample = action_items[0]
        print(f"  Assigned To: {sample.get('speaker')}")
        print(f"  Task: {sample.get('task')}")
        print(f"  Deadline: {sample.get('deadline')}")
        print(f"  Priority: {sample.get('priority')}")
        print(f"  Status: {sample.get('status')}")
        
    # 4. Final Minutes
    print("\nRunning Final Minutes Generation...")
    minutes = summarizer.generate_final_minutes(mock_segments, "Q3 Budget Review", "2026-07-15")
    
    print("Final Minutes Results:")
    print(f"  Executive Summary: '{minutes.get('executive_summary')[:100]}...'")
    print(f"  Participants: {minutes.get('participants')}")
    print(f"  Agenda: {minutes.get('agenda')}")
    print(f"  Discussion Points Count: {len(minutes.get('discussion', []))}")
    
    assert "executive_summary" in minutes, "Missing 'executive_summary'"
    assert "participants" in minutes, "Missing 'participants'"
    assert "discussion" in minutes, "Missing 'discussion'"
    
    print("\n=== AISummarizer Module Test Passed ===")
    return True

if __name__ == "__main__":
    test_summarizer_module()
