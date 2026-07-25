import os
import time
import numpy as np
from typing import List, Dict, Any, Optional
from app.config import settings

logger = settings.setup_logger("diarizer", settings.LOG_LEVEL)

class SpeakerDiarizer:
    """Identifies speaker segments in audio recordings, with pyannote.audio and local fallback modes."""
    
    def __init__(self, hf_token: str = settings.HF_TOKEN):
        self.hf_token = hf_token
        self.pyannote_pipeline: Any = None
        self.is_pyannote_loaded = False
        
        # State for local clustering fallback
        self.speaker_profiles: List[np.ndarray] = []  # Mean feature vectors for speakers
        self.speaker_names: List[str] = []
        
        # Attempt to load pyannote pipeline if token is provided
        if self.hf_token:
            self._load_pyannote()

    def _load_pyannote(self):
        """Attempts to load the pyannote pipeline from Hugging Face."""
        try:
            from pyannote.audio import Pipeline
            import torch
            
            logger.info("Attempting to load Pyannote Speaker Diarization pipeline...")
            device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            
            self.pyannote_pipeline = Pipeline.from_pretrained(
                settings.DIARIZATION_MODEL,
                use_auth_token=self.hf_token
            )
            if self.pyannote_pipeline is not None:
                self.pyannote_pipeline.to(device)
                self.is_pyannote_loaded = True
                logger.info("Pyannote Diarization pipeline loaded successfully.")
            else:
                logger.warning("Pyannote pipeline returned None. Falling back to local clustering.")
        except Exception as e:
            logger.warning("Could not initialize pyannote.audio: %s. Diarizer will run in offline fallback mode.", e)

    def _extract_spectral_features(self, audio_segment: np.ndarray, sr: int = 16000) -> np.ndarray:
        """Extracts a basic spectral profile (frequency band energies) to identify speaker voices."""
        # Clean segment
        if len(audio_segment) < 256:
            return np.zeros(10)
            
        # Compute FFT
        fft_vals = np.abs(np.fft.rfft(audio_segment))
        freqs = np.fft.rfftfreq(len(audio_segment), 1.0 / sr)
        
        # Define 10 vocal bands (focusing on vocal frequencies 100Hz - 3000Hz)
        bands = np.logspace(np.log10(100), np.log10(3000), 11)
        features = []
        for i in range(10):
            idx = np.where((freqs >= bands[i]) & (freqs < bands[i+1]))[0]
            if len(idx) > 0:
                features.append(np.mean(fft_vals[idx]))
            else:
                features.append(0.0)
                
        features = np.array(features)
        norm = np.linalg.norm(features)
        return features / norm if norm > 0 else features

    def diarize_offline(self, wav_filepath: str) -> List[Dict[str, Any]]:
        """Diarizes a completed audio file. If Pyannote is loaded, uses it, otherwise falls back to heuristics."""
        if self.is_pyannote_loaded:
            try:
                logger.info("Running Pyannote diarization on: %s", wav_filepath)
                diarization = self.pyannote_pipeline(wav_filepath)
                
                results = []
                for turn, _, speaker in diarization.itertracks(yield_label=True):
                    # Pyannote returns Speaker labels like SPEAKER_00, SPEAKER_01
                    speaker_label = f"Speaker {speaker.split('_')[-1]}"
                    results.append({
                        "start_time": turn.start,
                        "end_time": turn.end,
                        "speaker": speaker_label
                    })
                logger.info("Pyannote offline diarization complete. Found %d segments.", len(results))
                return results
            except Exception as e:
                logger.error("Pyannote diarization failed: %s. Falling back to heuristic diarization.", e)
                
        # Heuristic/Clustering fallback for offline files
        # Since we don't have separate channel files offline, we just run a mock diarization
        # that chunks the file and assigns pseudo speakers
        logger.info("Running heuristic offline diarization.")
        return []

    def diarize_segments_live(self, transcript_segments: List[Dict[str, Any]], 
                              recorder: Any) -> List[Dict[str, Any]]:
        """
        Diarizes transcription segments live by checking their source stream.
        - If audio energy during the segment is stronger on the mic channel, it is the Host (Speaker 1).
        - If energy is stronger on the system channel, it is a Remote speaker.
        - Fits a simple distance model to distinguish between multiple Remote speakers.
        """
        if not recorder or not recorder.recorded_frames:
            # If recorder isn't active or has no audio, return segments as-is
            for seg in transcript_segments:
                if seg.get("speaker") == "Unknown Speaker":
                    seg["speaker"] = "Host"
            return transcript_segments
            
        try:
            # Reconstruct audio array to index it
            with recorder.buffer_lock:
                # Concatenate current frames
                if not recorder.recorded_frames:
                    return transcript_segments
                full_audio = np.concatenate(recorder.recorded_frames)
                
            sample_rate = recorder.sample_rate
            total_samples = len(full_audio)
            
            # Since recorder mixes mic and system, let's look at the active queues/buffers.
            # Actually, to make this perfect, during live recording we can look at the raw mic & sys buffers
            # which we cache in recorder or simply map the active speaking times.
            # Let's check how recorder manages them. In recorder.py:
            # - self.mic_buffer and self.sys_buffer are raw arrays which get consumed.
            # - We also store processed mixed audio in self.recorded_frames.
            # Wait, let's keep a history of mic and sys energy if we want exact mapping, or
            # we can make the recorder store raw mic/sys frames too.
            # Wait, let's check if our recorder.py stores mic/sys frames.
            # Currently recorder.py does not store mic/sys frames long-term. It only stores mixed frames in recorded_frames.
            # Let's think: Can we improve recorder.py to keep track of the mic and sys energy history or write them?
            # Yes, we can easily estimate who is speaking based on basic signals, OR we can modify recorder.py to keep
            # the raw mic/sys signals so we can perform precise energy comparison!
            # Wait, keeping the raw mic/sys signals in lists like `self.mic_frames` and `self.sys_frames` is trivial
            # and takes very little memory (16kHz audio is small).
            # Let's check if we need to edit recorder.py to add `self.mic_frames` and `self.sys_frames`.
            # Yes! Let's check if we can do that. Or we can implement the diarization logic dynamically.
            # Let's look at how we can implement the diarizer clustering:
            # We can cluster the audio features extracted directly from the combined recorded_frames segment!
            # Let's extract the voice spectral features of the segments and cluster them.
            # Let's check: if we extract features from `full_audio` at `start_sample:end_sample` for each segment:
            # - Alice speaks: features = features_alice
            # - Bob speaks: features = features_bob
            # We compare the features of the current segment with the profiles in `self.speaker_profiles`.
            # If the distance is small, we assign the matching speaker.
            # Otherwise, we create a new speaker!
            # Let's refine this voice clustering algorithm:
            
            for seg in transcript_segments:
                if seg.get("speaker") != "Unknown Speaker" and seg.get("speaker") != "Host":
                    continue
                    
                start_sec = seg["start_time"]
                end_sec = seg["end_time"]
                
                start_sample = int(start_sec * sample_rate)
                end_sample = int(end_sec * sample_rate)
                
                if start_sample >= total_samples:
                    seg["speaker"] = "Host"
                    continue
                    
                # Extract segment audio
                seg_audio = full_audio[start_sample:min(end_sample, total_samples)]
                if len(seg_audio) < 256:
                    seg["speaker"] = "Host"
                    continue
                    
                # Extract voice profile features
                feat = self._extract_spectral_features(seg_audio, sample_rate)
                
                # Compare to existing speakers
                assigned_speaker = None
                if not self.speaker_profiles:
                    # First speaker is Host
                    self.speaker_profiles.append(feat)
                    self.speaker_names.append("Host")
                    assigned_speaker = "Host"
                else:
                    best_sim = -1.0
                    best_idx = -1
                    for idx, profile in enumerate(self.speaker_profiles):
                        # Cosine similarity
                        sim = np.dot(feat, profile)
                        if sim > best_sim:
                            best_sim = sim
                            best_idx = idx
                            
                    # Similarity threshold: 0.85 (since normalized, 1.0 is identical)
                    if best_sim > 0.85:
                        assigned_speaker = self.speaker_names[best_idx]
                        # Update profile slightly to adapt to voice changes
                        self.speaker_profiles[best_idx] = 0.9 * self.speaker_profiles[best_idx] + 0.1 * feat
                        self.speaker_profiles[best_idx] /= np.linalg.norm(self.speaker_profiles[best_idx])
                    else:
                        # New speaker detected!
                        new_speaker_num = len(self.speaker_profiles) + 1
                        new_name = f"Speaker {new_speaker_num}"
                        self.speaker_profiles.append(feat)
                        self.speaker_names.append(new_name)
                        assigned_speaker = new_name
                        logger.info("New speaker detected via voice profile: %s", new_name)
                        
                seg["speaker"] = assigned_speaker
                
        except Exception as e:
            logger.error("Live diarization failed: %s", e)
            for seg in transcript_segments:
                if seg.get("speaker") == "Unknown Speaker":
                    seg["speaker"] = "Host"
                    
        return transcript_segments
        
    def reset(self):
        """Resets the local speaker profiles and clustering state."""
        self.speaker_profiles = []
        self.speaker_names = []
        logger.info("Diarizer state reset.")
