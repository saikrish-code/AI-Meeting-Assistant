import os
import time
import queue
import threading
import numpy as np
import torch
from faster_whisper import WhisperModel
from typing import List, Dict, Any, Optional, Callable
from app.config import settings

logger = settings.setup_logger("transcriber", settings.LOG_LEVEL)

class LiveTranscriber:
    """Manages real-time transcription of audio streams using a local faster-whisper model."""
    
    def __init__(self, model_size: str = settings.WHISPER_MODEL_SIZE):
        self.model_size = model_size
        self.model: Optional[WhisperModel] = None
        self.is_running = False
        self.thread: Optional[threading.Thread] = None
        
        # Audio buffer for transcription (accumulated samples)
        self.audio_buffer = np.zeros(0, dtype=np.float32)
        self.buffer_lock = threading.Lock()
        
        # Callbacks
        self.on_segment_callback: Optional[Callable[[Dict[str, Any]], None]] = None
        
        # Keep track of transcription state
        self.segments: List[Dict[str, Any]] = []
        self.last_processed_idx = 0
        self.sample_rate = 16000
        
        # Time counter to track offset
        self.meeting_start_time = 0.0

    def load_model(self) -> bool:
        """Loads the Whisper model into memory. Detects CUDA availability."""
        if self.model is not None:
            return True
            
        try:
            device = "cuda" if torch.cuda.is_available() else "cpu"
            compute_type = "float16" if device == "cuda" else "int8"
            
            logger.info("Loading Whisper model '%s' on device '%s' (compute_type: %s)...", 
                        self.model_size, device, compute_type)
            
            # Download and store model locally in models/
            self.model = WhisperModel(
                self.model_size,
                device=device,
                compute_type=compute_type,
                download_root=settings.MODELS_DIR
            )
            logger.info("Whisper model loaded successfully.")
            return True
        except Exception as e:
            logger.error("Failed to load Whisper model: %s", e, exc_info=True)
            return False

    def start(self, audio_queue: queue.Queue, on_segment_callback: Callable[[Dict[str, Any]], None]) -> bool:
        """Starts the transcription background thread."""
        if self.is_running:
            logger.warning("Transcriber is already running.")
            return False
            
        self.on_segment_callback = on_segment_callback
        self.audio_buffer = np.zeros(0, dtype=np.float32)
        self.segments = []
        self.meeting_start_time = time.time()
        
        # Load model if not loaded yet
        if not self.load_model():
            return False
            
        self.is_running = True
        self.thread = threading.Thread(
            target=self._transcription_loop,
            args=(audio_queue,),
            name="TranscriberThread",
            daemon=True
        )
        self.thread.start()
        logger.info("Transcriber thread started.")
        return True

    def stop(self):
        """Stops the transcriber thread and clears the buffers."""
        if not self.is_running:
            return
            
        logger.info("Stopping transcriber...")
        self.is_running = False
        if self.thread:
            self.thread.join(timeout=3.0)
            self.thread = None
        logger.info("Transcriber stopped.")

    def _transcription_loop(self, audio_queue: queue.Queue):
        """Pulls audio chunks from the queue and transcribes periodically."""
        last_transcribe_time = time.time()
        min_interval = 2.5  # Transcribe every 2.5 seconds
        
        while self.is_running:
            # 1. Drain the queue and append to the buffer
            new_data_received = False
            while not audio_queue.empty():
                try:
                    chunk = audio_queue.get_nowait()
                    with self.buffer_lock:
                        self.audio_buffer = np.concatenate((self.audio_buffer, chunk))
                    new_data_received = True
                except queue.Empty:
                    break
            
            # 2. Check if it is time to transcribe
            current_time = time.time()
            if new_data_received and (current_time - last_transcribe_time >= min_interval):
                self._run_transcription()
                last_transcribe_time = current_time
                
            time.sleep(0.1)

    def _run_transcription(self):
        """Performs transcription on the accumulated audio buffer and sends updates via callback."""
        with self.buffer_lock:
            # Do not transcribe if buffer is too short (less than 0.5s of audio)
            if len(self.audio_buffer) < 0.5 * self.sample_rate:
                return
            audio_data = self.audio_buffer.copy()
            
        try:
            # Run faster-whisper transcription
            # beam_size=3 is a good balance between accuracy and speed
            segments, info = self.model.transcribe(
                audio_data,
                beam_size=3,
                vad_filter=True,
                vad_parameters=dict(min_speech_duration_ms=250),
                language="en"  # Force English for stability or omit to auto-detect
            )
            
            new_segments_list = []
            for s in segments:
                new_segments_list.append({
                    "start_time": s.start,
                    "end_time": s.end,
                    "text": s.text.strip(),
                    # Speaker field will be populated later by diarizer
                    "speaker": "Unknown Speaker"
                })
                
            # If segments were found, call callback
            if new_segments_list and self.on_segment_callback:
                self.on_segment_callback({
                    "is_final": False,
                    "segments": new_segments_list
                })
                
        except Exception as e:
            logger.error("Error during transcription: %s", e)
            
    def transcribe_file(self, filepath: str) -> List[Dict[str, Any]]:
        """Static/offline utility to transcribe an entire audio file."""
        if not self.load_model():
            logger.error("Failed to load model for offline transcription.")
            return []
            
        try:
            logger.info("Transcribing file offline: %s", filepath)
            segments, info = self.model.transcribe(
                filepath,
                beam_size=5,
                vad_filter=True
            )
            
            results = []
            for s in segments:
                results.append({
                    "start_time": s.start,
                    "end_time": s.end,
                    "text": s.text.strip(),
                    "speaker": "Unknown Speaker"
                })
            logger.info("Offline transcription complete. Generated %d segments.", len(results))
            return results
        except Exception as e:
            logger.error("Offline transcription failed: %s", e, exc_info=True)
            return []
