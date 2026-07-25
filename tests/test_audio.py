import os
import sys
import time

# Ensure workspace root is in sys.path for importing app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import settings
from app.audio.recorder import AudioRecorder

def test_audio_module():
    print("=== Testing Audio Recording Module ===")
    
    # 1. Get devices
    mics, loops = AudioRecorder.get_devices()
    print("\nAvailable Microphones:")
    for m in mics:
        print(f"  ID {m['id']}: {m['name']} (Sample Rate: {m['default_samplerate']})")
        
    print("\nAvailable System Loopback Devices:")
    for l in loops:
        print(f"  ID {l['id']}: {l['name']} (Sample Rate: {l['default_samplerate']})")
        
    if not mics and not loops:
        print("ERROR: No input or loopback audio devices found. Audio recording cannot proceed.")
        return False
        
    # 2. Select first mic and/or system loopback device if available
    mic_id = mics[0]['id'] if mics else None
    sys_id = loops[0]['id'] if loops else None
    
    print(f"\nSelected Microphone Device ID: {mic_id}")
    print(f"Selected System Audio Device ID: {sys_id}")
    
    # 3. Create test file path
    test_wav = os.path.join(settings.MEETINGS_DIR, "test_recording.wav")
    if os.path.exists(test_wav):
        try:
            os.remove(test_wav)
        except Exception as e:
            print(f"Could not remove existing file: {e}")
            
    # 4. Instantiate and start recorder
    recorder = AudioRecorder()
    print(f"\nStarting 3-second recording to: {test_wav}")
    
    success = recorder.start(output_filepath=test_wav, mic_id=mic_id, sys_id=sys_id)
    if not success:
        print("ERROR: Failed to start recording.")
        return False
        
    # 5. Let it record for 3 seconds
    time.sleep(3.0)
    
    # 6. Stop recorder
    print("Stopping recording...")
    duration = recorder.stop()
    print(f"Stopped. Reported Duration: {duration:.2f} seconds.")
    
    # 7. Verify file creation
    if not os.path.exists(test_wav):
        print(f"ERROR: WAV file was not created at {test_wav}.")
        return False
        
    file_size = os.path.getsize(test_wav)
    print(f"WAV file created successfully. Size: {file_size} bytes ({file_size/1024:.2f} KB).")
    
    if file_size == 0:
        print("ERROR: Created WAV file is empty.")
        return False
        
    print("\n=== Audio Module Test Passed Successfully ===")
    return True

if __name__ == "__main__":
    test_audio_module()
