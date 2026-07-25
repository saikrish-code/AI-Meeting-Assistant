import os
import sys
import numpy as np
import soundfile as sf

# Ensure workspace root is in sys.path for importing app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import settings
from app.transcription.transcriber import LiveTranscriber
from app.diarization.diarizer import SpeakerDiarizer

def test_transcription_module():
    print("=== Testing Transcription & Diarization Module ===")
    
    # 1. Create a dummy audio WAV file
    os.makedirs(settings.MEETINGS_DIR, exist_ok=True)
    dummy_wav = os.path.join(settings.MEETINGS_DIR, "dummy_vocal_test.wav")
    
    sr = 16000
    duration = 2.0  # 2 seconds
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    
    # Let's synthesize a compound wave (simulating some audio)
    audio = 0.5 * np.sin(2 * np.pi * 440 * t) + 0.2 * np.sin(2 * np.pi * 880 * t)
    # Clip to valid wav range
    audio = np.clip(audio, -1.0, 1.0).astype(np.float32)
    
    sf.write(dummy_wav, audio, sr, subtype='PCM_16')
    print(f"Generated dummy audio file for testing at: {dummy_wav}")
    
    try:
        # 2. Instantiate Transcriber
        transcriber = LiveTranscriber(model_size="tiny")  # Use tiny for rapid test execution
        print("Initializing Whisper Model...")
        loaded = transcriber.load_model()
        if not loaded:
            print("ERROR: Failed to load Whisper Model.")
            return False
        print("Whisper Model loaded successfully.")
        
        # 3. Transcribe dummy file
        print("Transcribing dummy WAV file...")
        segments = transcriber.transcribe_file(dummy_wav)
        print(f"Transcribed successfully. Segments found: {len(segments)}")
        for i, s in enumerate(segments):
            print(f"  Segment {i}: [{s['start_time']:.2f}s - {s['end_time']:.2f}s] {s['speaker']}: '{s['text']}'")
            
        # 4. Instantiate Diarizer
        print("Initializing Speaker Diarizer...")
        diarizer = SpeakerDiarizer()
        print("Speaker Diarizer initialized successfully.")
        
        # Test live diarizer mapping with dummy segments
        dummy_segments = [
            {"start_time": 0.0, "end_time": 1.0, "text": "Hello", "speaker": "Unknown Speaker"},
            {"start_time": 1.0, "end_time": 2.0, "text": "World", "speaker": "Unknown Speaker"}
        ]
        
        # Setup dummy recorder mock with recorded_frames
        class MockRecorder:
            def __init__(self, frames, sr):
                self.recorded_frames = [frames]
                self.sample_rate = sr
                self.buffer_lock = threading.Lock()
                
        import threading
        mock_rec = MockRecorder(audio, sr)
        
        print("Running live diarization fallback clustering test...")
        diarized_segs = diarizer.diarize_segments_live(dummy_segments, mock_rec)
        print("Live Diarization results:")
        for s in diarized_segs:
            print(f"  [{s['start_time']:.2f}s - {s['end_time']:.2f}s] {s['speaker']}: '{s['text']}'")
            assert s['speaker'] != "Unknown Speaker", "Speaker was not assigned!"
            
        print("\n=== Transcription & Diarization Module Test Passed ===")
        return True
        
    except Exception as e:
        print(f"ERROR: Module test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
        
    finally:
        # Clean up
        if os.path.exists(dummy_wav):
            try:
                os.remove(dummy_wav)
            except Exception as e:
                print(f"Could not remove dummy file: {e}")

if __name__ == "__main__":
    test_transcription_module()
