import os
import sys

# Ensure workspace root is in sys.path for importing app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database.db_manager import DatabaseManager

def test_database_module():
    print("=== Testing Database Module ===")
    
    test_db_path = "meetings/test_meetings.db"
    
    # Remove test db if it exists
    if os.path.exists(test_db_path):
        try:
            os.remove(test_db_path)
        except Exception as e:
            print(f"Could not remove old test DB: {e}")
            
    # 1. Initialize
    db = DatabaseManager(db_path=test_db_path)
    
    # 2. Create meeting
    meeting_id = "test_meeting_2026"
    title = "Weekly Standup"
    date_str = "2026-07-15 10:00:00"
    participants = ["Alice", "Bob", "Charlie"]
    
    success = db.create_meeting(
        meeting_id=meeting_id,
        title=title,
        date_str=date_str,
        audio_path="meetings/test_meeting_2026/audio.wav",
        participants=participants
    )
    if not success:
        print("ERROR: Failed to create meeting record.")
        return False
        
    print("Meeting created successfully.")
    
    # 3. Add transcript segments
    segments = [
        {"speaker": "Alice", "text": "Hello everyone, let's start the meeting.", "start_time": 0.0, "end_time": 2.5},
        {"speaker": "Bob", "text": "Yes, I will finish the task by Friday.", "start_time": 3.0, "end_time": 6.2},
        {"speaker": "Charlie", "text": "I can help review the code.", "start_time": 7.0, "end_time": 9.5}
    ]
    
    success = db.add_transcript_segments(meeting_id, segments)
    if not success:
        print("ERROR: Failed to add transcript segments.")
        return False
        
    print("Transcript segments added successfully.")
    
    # 4. Add action items
    action_items = [
        {"speaker": "Bob", "task": "Finish project task", "deadline": "Friday", "priority": "High", "status": "Pending"},
        {"speaker": "Charlie", "task": "Review pull request", "deadline": "Monday", "priority": "Medium", "status": "Pending"}
    ]
    
    success = db.add_action_items(meeting_id, action_items)
    if not success:
        print("ERROR: Failed to add action items.")
        return False
        
    print("Action items added successfully.")
    
    # 5. Add decisions
    decisions = [
        {"speaker": "Alice", "decision_text": "Approved the project budget."}
    ]
    
    success = db.add_decisions(meeting_id, decisions)
    if not success:
        print("ERROR: Failed to add decisions.")
        return False
        
    print("Decisions added successfully.")
    
    # 6. Retrieve and verify
    meeting = db.get_meeting(meeting_id)
    if not meeting:
        print("ERROR: Failed to retrieve meeting.")
        return False
        
    print("\nVerifying Retrieved Data:")
    print(f"  Title: {meeting['title']} (Expected: {title})")
    print(f"  Participants: {meeting['participants']} (Expected: {participants})")
    print(f"  Transcript Segments Count: {len(meeting['transcript'])} (Expected: 3)")
    print(f"  Action Items Count: {len(meeting['action_items'])} (Expected: 2)")
    print(f"  Decisions Count: {len(meeting['decisions'])} (Expected: 1)")
    
    assert meeting['title'] == title, "Title mismatch!"
    assert meeting['participants'] == participants, "Participants mismatch!"
    assert len(meeting['transcript']) == 3, "Transcript length mismatch!"
    assert len(meeting['action_items']) == 2, "Action items length mismatch!"
    assert len(meeting['decisions']) == 1, "Decisions length mismatch!"
    
    # 7. Update metadata
    summary = "We discussed progress. Bob will finish by Friday. Alice approved the budget."
    success = db.update_meeting_metadata(meeting_id, duration_seconds=120, summary=summary)
    if not success:
        print("ERROR: Failed to update metadata.")
        return False
        
    updated_meeting = db.get_meeting(meeting_id)
    print(f"  Updated Summary: '{updated_meeting['summary']}'")
    print(f"  Updated Duration: {updated_meeting['duration_seconds']}s")
    assert updated_meeting['summary'] == summary, "Summary update failed!"
    assert updated_meeting['duration_seconds'] == 120, "Duration update failed!"
    
    # 8. Search
    results = db.search_meetings("pull request")
    print(f"Search Results Count: {len(results)} (Expected: 1)")
    if not results or results[0]['id'] != meeting_id:
        print("ERROR: Search failed to find the meeting.")
        return False
        
    # 9. List all
    all_meetings = db.get_all_meetings()
    print(f"All Meetings Count: {len(all_meetings)} (Expected: 1)")
    if len(all_meetings) != 1:
        print("ERROR: List meetings failed.")
        return False
        
    # 10. Delete
    success = db.delete_meeting(meeting_id)
    if not success:
        print("ERROR: Delete failed.")
        return False
        
    deleted_meeting = db.get_meeting(meeting_id)
    if deleted_meeting is not None:
        print("ERROR: Meeting was not deleted.")
        return False
        
    print("Delete verified successfully.")
    
    # Cleanup DB file
    if os.path.exists(test_db_path):
        try:
            os.remove(test_db_path)
        except Exception as e:
            print(f"Could not remove test DB: {e}")
            
    print("\n=== Database Module Test Passed Successfully ===")
    return True

if __name__ == "__main__":
    test_database_module()
