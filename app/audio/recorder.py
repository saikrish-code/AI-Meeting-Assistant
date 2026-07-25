from google.protobuf.internal.well_known_types import Any
import os
import time
import queue
import threading
import numpy as np
import sounddevice as sd
import soundfile as sf
from scipy.signal import butter, lfilter
from typing import List, Dict, Tuple, Optional, Callable
from app.config import settings

logger = settings.setup_logger("recorder", settings.LOG_LEVEL)

class AudioRecorder:
    """Handles multi-channel real-time audio recording, mixing, noise suppression, and file writing."""
    
    def __init__(self, sample_rate: int = 16000):
        self.sample_rate = sample_rate
        self.channels = 1  # Mono output for Whisper
        
        # Streams and state
        self.mic_stream: Optional[sd.InputStream] = None
        self.sys_stream: Optional[sd.InputStream] = None
        self.is_recording = False
        self.is_paused = False
        
        # Selected device IDs
        self.mic_device_id: Optional[int] = None
        self.sys_device_id: Optional[int] = None
        
        # Threading and synchronization queues
        self.mic_queue = queue.Queue()
        self.sys_queue = queue.Queue()
        self.mixed_queue = queue.Queue()  # Fed into live transcription
        
        # Raw buffers for mixing
        self.mic_buffer = np.zeros(0, dtype=np.float32)
        self.sys_buffer = np.zeros(0, dtype=np.float32)
        self.buffer_lock = threading.Lock()
        
        # Audio storage for saving final file
        self.recorded_frames: List[np.ndarray] = []
        
        # Thread handles
        self.mixing_thread: Optional[threading.Thread] = None
        self.writer_thread: Optional[threading.Thread] = None
        
        # File paths
        self.output_filepath: Optional[str] = None
        
        # Statistics
        self.duration = 0.0
        self.start_time = 0.0
        self.paused_duration = 0.0
        self.pause_start_time = 0.0

    @staticmethod
    def get_devices() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Queries and returns lists of available microphones and system audio loopback devices."""
        mic_devices = []
        sys_devices = []
        
        try:
            device_list = sd.query_devices()
            hostapis = sd.query_hostapis()
            
            # Find WASAPI index if on Windows
            wasapi_index = -1
            for i, api in enumerate(hostapis):
                if api['name'] == 'Windows WASAPI':
                    wasapi_index = i
                    break
                    
            for idx, dev in enumerate(device_list):
                # Standard input devices (Microphones)
                if dev['max_input_channels'] > 0:
                    mic_devices.append({
                        'id': idx,
                        'name': f"{dev['name']} ({hostapis[dev['hostapi']]['name']})",
                        'default_samplerate': dev['default_samplerate'],
                        'max_channels': dev['max_input_channels']
                    })
                
                # Loopback devices for system audio (requires WASAPI on Windows)
                if wasapi_index != -1 and dev['hostapi'] == wasapi_index:
                    # Windows WASAPI loopback devices are input devices with loopback in name
                    if 'loopback' in dev['name'].lower() or dev['max_input_channels'] > 0 and 'loopback' in dev['name'].lower():
                        sys_devices.append({
                            'id': idx,
                            'name': dev['name'],
                            'default_samplerate': dev['default_samplerate'],
                            'max_channels': dev['max_input_channels']
                        })
                    # Some systems don't explicitly say loopback in the name but are output loopbacks
                    elif dev['max_input_channels'] > 0 and ('speaker' in dev['name'].lower() or 'headphones' in dev['name'].lower() or 'realtek' in dev['name'].lower() or 'audio' in dev['name'].lower()):
                        # We add it as a potential loopback if it's WASAPI
                        sys_devices.append({
                            'id': idx,
                            'name': f"[Loopback] {dev['name']}",
                            'default_samplerate': dev['default_samplerate'],
                            'max_channels': dev['max_input_channels']
                        })
            
            # If no WASAPI system loopback found, search for stereo mix or loopbacks on other APIs
            if not sys_devices:
                for idx, dev in enumerate(device_list):
                    if dev['max_input_channels'] > 0 and ('stereo mix' in dev['name'].lower() or 'wave out' in dev['name'].lower() or 'loopback' in dev['name'].lower()):
                        sys_devices.append({
                            'id': idx,
                            'name': dev['name'],
                            'default_samplerate': dev['default_samplerate'],
                            'max_channels': dev['max_input_channels']
                        })
                        
        except Exception as e:
            logger.error("Error querying audio devices: %s", e, exc_info=True)
            
        return mic_devices, sys_devices

    def _apply_noise_suppression(self, data: np.ndarray) -> np.ndarray:
        """Applies a butterworth bandpass filter to focus on human voice (80Hz to 4000Hz)."""
        try:
            nyquist = 0.5 * self.sample_rate
            low = 80.0 / nyquist
            high = 4000.0 / nyquist
            b, a = butter(4, [low, high], btype='band')
            filtered_data = lfilter(b, a, data)
            return filtered_data.astype(np.float32)
        except Exception as e:
            logger.warning("Noise suppression failed, using raw audio: %s", e)
            return data

    def _mic_callback(self, indata: np.ndarray, frames: int, time_info: Any, status: Any):
        """Callback for microphone input stream."""
        if status:
            logger.warning("Mic status: %s", status)
        if self.is_recording and not self.is_paused:
            # indata shape: (frames, channels)
            # convert to mono float32
            mono_data = np.mean(indata, axis=1).astype(np.float32)
            self.mic_queue.put(mono_data)

    def _sys_callback(self, indata: np.ndarray, frames: int, time_info: Any, status: Any):
        """Callback for system output (loopback) stream."""
        if status:
            logger.warning("Sys status: %s", status)
        if self.is_recording and not self.is_paused:
            mono_data = np.mean(indata, axis=1).astype(np.float32)
            self.sys_queue.put(mono_data)

    def _mixing_loop(self):
        """Background loop that mixes mic and system audio queues, aligning sample rates and levels."""
        logger.info("Mixing thread started.")
        
        while self.is_recording:
            # Fetch from mic and system queues and append to internal buffers
            while not self.mic_queue.empty():
                data = self.mic_queue.get()
                with self.buffer_lock:
                    self.mic_buffer = np.concatenate((self.mic_buffer, data))
                    
            while not self.sys_queue.empty():
                data = self.sys_queue.get()
                with self.buffer_lock:
                    self.sys_buffer = np.concatenate((self.sys_buffer, data))
            
            # Mix available samples
            with self.buffer_lock:
                mic_len = len(self.mic_buffer)
                sys_len = len(self.sys_buffer)
                
                # Determine how many samples we can process
                if self.mic_stream and self.sys_stream:
                    # Both recording, mix what we have common
                    mix_len = min(mic_len, sys_len)
                    if mix_len > 0:
                        mic_part = self.mic_buffer[:mix_len]
                        sys_part = self.sys_buffer[:mix_len]
                        
                        # Apply weights (0.6 mic, 0.4 system to balance voice and system sound)
                        mixed = (0.6 * mic_part) + (0.4 * sys_part)
                        
                        # Consume from buffers
                        self.mic_buffer = self.mic_buffer[mix_len:]
                        self.sys_buffer = self.sys_buffer[mix_len:]
                        
                        self._process_mixed_chunk(mixed)
                elif self.mic_stream:
                    # Mic only
                    if mic_len > 0:
                        mixed = self.mic_buffer
                        self.mic_buffer = np.zeros(0, dtype=np.float32)
                        self._process_mixed_chunk(mixed)
                elif self.sys_stream:
                    # System only
                    if sys_len > 0:
                        mixed = self.sys_buffer
                        self.sys_buffer = np.zeros(0, dtype=np.float32)
                        self._process_mixed_chunk(mixed)
            
            time.sleep(0.01)  # Sleep briefly to avoid high CPU usage
            
        logger.info("Mixing thread ended.")

    def _process_mixed_chunk(self, chunk: np.ndarray):
        """Performs noise suppression, stores frames for the WAV file, and updates live queues."""
        # 1. Apply Noise Suppression
        processed = self._apply_noise_suppression(chunk)
        
        # 2. Add to output list
        self.recorded_frames.append(processed)
        
        # 3. Add to live transcriber queue
        self.mixed_queue.put(processed)

    def start(self, output_filepath: str, mic_id: Optional[int] = None, sys_id: Optional[int] = None) -> bool:
        """Starts the audio recording process."""
        if self.is_recording:
            logger.warning("Recording is already in progress.")
            return False
            
        self.output_filepath = output_filepath
        self.mic_device_id = mic_id
        self.sys_device_id = sys_id
        
        # Reset buffers and stats
        self.recorded_frames = []
        self.mic_buffer = np.zeros(0, dtype=np.float32)
        self.sys_buffer = np.zeros(0, dtype=np.float32)
        self.duration = 0.0
        self.paused_duration = 0.0
        self.start_time = time.time()
        
        self.is_recording = True
        self.is_paused = False
        
        # Empty queues
        while not self.mic_queue.empty(): self.mic_queue.get()
        while not self.sys_queue.empty(): self.sys_queue.get()
        while not self.mixed_queue.empty(): self.mixed_queue.get()
        
        # Open Microphone Stream
        if mic_id is not None:
            try:
                device_info = sd.query_devices(mic_id)
                # Find best channels (default to mono/stereo input)
                channels = min(1, int(device_info['max_input_channels']))
                samplerate = int(device_info['default_samplerate'])
                
                logger.info("Opening Mic stream. Device: %s, Channels: %d, Rate: %d", device_info['name'], channels, samplerate)
                self.mic_stream = sd.InputStream(
                    device=mic_id,
                    channels=channels,
                    samplerate=samplerate,
                    callback=self._mic_callback,
                    dtype='float32'
                )
                self.mic_stream.start()
            except Exception as e:
                logger.error("Failed to open Microphone stream: %s", e)
                self.stop()
                return False
                
        # Open System Loopback Stream
        if sys_id is not None:
            try:
                device_info = sd.query_devices(sys_id)
                channels = min(1, int(device_info['max_input_channels']))
                samplerate = int(device_info['default_samplerate'])
                
                logger.info("Opening System loopback stream. Device: %s, Channels: %d, Rate: %d", device_info['name'], channels, samplerate)
                self.sys_stream = sd.InputStream(
                    device=sys_id,
                    channels=channels,
                    samplerate=samplerate,
                    callback=self._sys_callback,
                    dtype='float32'
                )
                self.sys_stream.start()
            except Exception as e:
                logger.error("Failed to open System Audio stream: %s", e)
                self.stop()
                return False
                
        if not self.mic_stream and not self.sys_stream:
            logger.error("Neither microphone nor system loopback stream could be opened.")
            self.is_recording = False
            return False
            
        # Start background mixing thread
        self.mixing_thread = threading.Thread(target=self._mixing_loop, name="AudioMixingThread", daemon=True)
        self.mixing_thread.start()
        
        logger.info("Recording started successfully. Output WAV will be saved to: %s", output_filepath)
        return True

    def pause(self):
        """Pauses the recording session."""
        if self.is_recording and not self.is_paused:
            self.is_paused = True
            self.pause_start_time = time.time()
            logger.info("Recording paused.")

    def resume(self):
        """Resumes the recording session."""
        if self.is_recording and self.is_paused:
            self.is_paused = False
            self.paused_duration += time.time() - self.pause_start_time
            logger.info("Recording resumed.")

    def stop(self) -> float:
        """Stops recording, joins threads, and saves the final WAV audio file."""
        if not self.is_recording:
            return 0.0
            
        logger.info("Stopping audio recording...")
        self.is_recording = False
        
        # Stop and close streams
        if self.mic_stream:
            try:
                self.mic_stream.stop()
                self.mic_stream.close()
            except Exception as e:
                logger.warning("Error closing mic stream: %s", e)
            self.mic_stream = None
            
        if self.sys_stream:
            try:
                self.sys_stream.stop()
                self.sys_stream.close()
            except Exception as e:
                logger.warning("Error closing sys stream: %s", e)
            self.sys_stream = None
            
        # Wait for mixing thread to finish processing
        if self.mixing_thread:
            self.mixing_thread.join(timeout=2.0)
            self.mixing_thread = None
            
        # Calculate final duration
        end_time = time.time()
        self.duration = max(0.0, end_time - self.start_time - self.paused_duration)
        
        # Save output WAV file
        if self.recorded_frames and self.output_filepath:
            try:
                # Concatenate all numpy array chunks
                full_audio = np.concatenate(self.recorded_frames)
                
                # Double-check clip range to avoid clipping distortion
                full_audio = np.clip(full_audio, -1.0, 1.0)
                
                # Write to WAV file using soundfile
                os.makedirs(os.path.dirname(self.output_filepath), exist_ok=True)
                sf.write(self.output_filepath, full_audio, self.sample_rate, subtype='PCM_16')
                logger.info("WAV audio saved successfully to %s. Duration: %.2fs", self.output_filepath, self.duration)
            except Exception as e:
                logger.error("Failed to write output WAV file: %s", e, exc_info=True)
        else:
            logger.warning("No audio frames recorded, WAV file not created.")
            
        return self.duration

    def get_current_duration(self) -> float:
        """Returns the active duration of the current recording session in seconds."""
        if not self.is_recording:
            return self.duration
        if self.is_paused:
            return self.pause_start_time - self.start_time - self.paused_duration
        return time.time() - self.start_time - self.paused_duration
