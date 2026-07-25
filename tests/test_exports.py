import os
import sys

# Ensure workspace root is in sys.path for importing app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import settings
from app.exports.exporter import MeetingExporter

def test_exports_module():
    print("=== Testing Meeting Exporter Module ===")
    
    # 1. Setup mock meeting data structure
    mock_meeting = {
        "title": "Project Kickoff Meeting",
        "date": "2026-07-15 11:00",
        "duration_seconds": 185,
        "participants": ["Alice (Host)", "Bob", "Charlie"],
        "summary": "This was the initial takeoff meeting for the AI Assistant. Alice introduced the roadmap, Bob agreed to build the audio system, and Charlie focused on DB schemas.",
        "decisions": [
            {"speaker": "Alice", "decision_text": "We will use Python 3.12 and CustomTkinter for GUI."},
            {"speaker": "Charlie", "decision_text": "We will use local SQLite and fallback semantic matching."}
        ],
        "action_items": [
            {"task": "Build the real-time audio capture classes", "speaker": "Bob", "deadline": "Friday", "priority": "High", "status": "Pending"},
            {"task": "Create the SQLite schema manager", "speaker": "Charlie", "deadline": "Monday", "priority": "Medium", "status": "Pending"},
            {"task": "Design the CustomTkinter sidebar UI layout", "speaker": "Alice", "deadline": "Next Tuesday", "priority": "High", "status": "Pending"}
        ],
        "transcript": [
            {"speaker": "Alice", "text": "Welcome everyone to our project kickoff. Let's make this fast.", "start_time": 0.0, "end_time": 4.5},
            {"speaker": "Bob", "text": "I can build the audio recorder using sounddevice loopbacks.", "start_time": 10.0, "end_time": 16.0},
            {"speaker": "Charlie", "text": "And I will prepare the database and vector files.", "start_time": 30.0, "end_time": 37.0},
            {"speaker": "Alice", "text": "Perfect. Let's review progress next week.", "start_time": 50.0, "end_time": 55.0},
            {"speaker": "Bob", "text": "Sounds good to me.", "start_time": 120.0, "end_time": 122.0},
            {"speaker": "Charlie", "text": "I am on it.", "start_time": 180.0, "end_time": 185.0}
        ]
    }
    
    # 2. Paths
    export_dir = os.path.join(settings.MEETINGS_DIR, "test_exports")
    os.makedirs(export_dir, exist_ok=True)
    
    txt_path = os.path.join(export_dir, "meeting_report.txt")
    md_path = os.path.join(export_dir, "meeting_report.md")
    docx_path = os.path.join(export_dir, "meeting_report.docx")
    pdf_path = os.path.join(export_dir, "meeting_report.pdf")
    
    # Remove existing if any
    for path in [txt_path, md_path, docx_path, pdf_path]:
        if os.path.exists(path):
            try: os.remove(path)
            except: pass
            
    # 3. Export each
    print("Exporting plain text TXT...")
    success_txt = MeetingExporter.export_to_txt(mock_meeting, txt_path)
    assert success_txt and os.path.exists(txt_path) and os.path.getsize(txt_path) > 0, "TXT export failed!"
    
    print("Exporting markdown MD...")
    success_md = MeetingExporter.export_to_markdown(mock_meeting, md_path)
    assert success_md and os.path.exists(md_path) and os.path.getsize(md_path) > 0, "Markdown export failed!"
    
    print("Exporting MS Word DOCX...")
    success_docx = MeetingExporter.export_to_docx(mock_meeting, docx_path)
    assert success_docx and os.path.exists(docx_path) and os.path.getsize(docx_path) > 0, "DOCX export failed!"
    
    print("Exporting ReportLab PDF with matplotlib speaker contribution chart...")
    success_pdf = MeetingExporter.export_to_pdf(mock_meeting, pdf_path)
    assert success_pdf and os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0, "PDF export failed!"
    
    # Verify that the speaker chart PNG was also created
    chart_path = pdf_path.replace(".pdf", "_speakers.png")
    assert os.path.exists(chart_path) and os.path.getsize(chart_path) > 0, "Speaker distribution chart PNG was not created!"
    
    print(f"All reports exported successfully to: {export_dir}")
    
    # 4. Clean up test files to leave workspace tidy
    for path in [txt_path, md_path, docx_path, pdf_path, chart_path]:
        if os.path.exists(path):
            try: os.remove(path)
            except: pass
    try: os.rmdir(export_dir)
    except: pass
    
    print("=== Meeting Exporter Test Passed ===")
    return True

if __name__ == "__main__":
    test_exports_module()
