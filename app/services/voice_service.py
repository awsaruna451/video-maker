"""
Voice and audio service for text-to-speech functionality
"""
import os
import logging
from typing import Optional, List
from pathlib import Path
import tempfile

# Text-to-speech imports
try:
    from gtts import gTTS
    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False

try:
    import pyttsx3
    PYTTSX3_AVAILABLE = True
except ImportError:
    PYTTSX3_AVAILABLE = False

try:
    import moviepy
    MOVIEPY_AVAILABLE = True
except ImportError:
    MOVIEPY_AVAILABLE = False

try:
    from pydub import AudioSegment
    from pydub.playback import play
    PYDUB_AVAILABLE = True
except ImportError:
    PYDUB_AVAILABLE = False

from app.core.config import AUDIO_DIR, TEMP_DIR
from app.utils.file_utils import ensure_directory_exists

logger = logging.getLogger(__name__)

class VoiceService:
    """
    Service for text-to-speech and audio processing
    """
    
    def __init__(self):
        self.audio_dir = AUDIO_DIR
        self.temp_dir = TEMP_DIR
        ensure_directory_exists(self.audio_dir)
        ensure_directory_exists(self.temp_dir)
        
        # Initialize pyttsx3 engine if available
        self.tts_engine = None
        if PYTTSX3_AVAILABLE:
            try:
                self.tts_engine = pyttsx3.init()
                self._configure_tts_engine()
                logger.info("✅ pyttsx3 TTS engine initialized successfully")
            except Exception as e:
                logger.warning(f"⚠️  Failed to initialize pyttsx3: {str(e)}")
                self.tts_engine = None
    
    def _configure_tts_engine(self):
        """Configure the TTS engine settings"""
        if self.tts_engine:
            # Set voice properties
            voices = self.tts_engine.getProperty('voices')
            if voices:
                # Try to find a female voice (usually index 1)
                if len(voices) > 1:
                    self.tts_engine.setProperty('voice', voices[1].id)
                else:
                    self.tts_engine.setProperty('voice', voices[0].id)
            
            # Set speech rate (words per minute)
            self.tts_engine.setProperty('rate', 150)
            
            # Set volume (0.0 to 1.0)
            self.tts_engine.setProperty('volume', 0.9)
    
    def text_to_speech(self, text: str, output_path: str, voice_type: str = "gtts", 
                      language: str = "en", slow: bool = False) -> str:
        """
        Convert text to speech and save as audio file
        
        Args:
            text: Text to convert to speech
            output_path: Path to save the audio file
            voice_type: Type of TTS to use ("gtts" or "pyttsx3")
            language: Language code (e.g., "en", "es", "fr")
            slow: Whether to speak slowly (for gTTS)
        
        Returns:
            Path to the generated audio file
        """
        logger.info(f"🎤 Converting text to speech...")
        logger.info(f"📝 Text length: {len(text)} characters")
        logger.info(f"🗣️  Voice type: {voice_type}, Language: {language}")
        
        try:
            if voice_type == "gtts" and GTTS_AVAILABLE:
                return self._gtts_speech(text, output_path, language, slow)
            elif voice_type == "pyttsx3" and PYTTSX3_AVAILABLE and self.tts_engine:
                return self._pyttsx3_speech(text, output_path)
            else:
                # Fallback to available method
                if GTTS_AVAILABLE:
                    logger.warning(f"⚠️  {voice_type} not available, falling back to gTTS")
                    return self._gtts_speech(text, output_path, language, slow)
                elif PYTTSX3_AVAILABLE and self.tts_engine:
                    logger.warning(f"⚠️  {voice_type} not available, falling back to pyttsx3")
                    return self._pyttsx3_speech(text, output_path)
                else:
                    raise ValueError("No TTS engine available. Please install gTTS or pyttsx3")
                    
        except Exception as e:
            logger.error(f"❌ Error in text-to-speech: {str(e)}")
            raise
    
    def _gtts_speech(self, text: str, output_path: str, language: str, slow: bool) -> str:
        """Generate speech using Google Text-to-Speech"""
        logger.info(f"🌐 Using Google Text-to-Speech...")
        
        # Create gTTS object
        tts = gTTS(text=text, lang=language, slow=slow)
        
        # Save to file
        tts.save(output_path)
        
        logger.info(f"✅ gTTS audio saved: {output_path}")
        return output_path
    
    def _pyttsx3_speech(self, text: str, output_path: str) -> str:
        """Generate speech using pyttsx3"""
        logger.info(f"🔊 Using pyttsx3 Text-to-Speech...")
        
        # Save to temporary file first
        temp_path = str(self.temp_dir / "temp_speech.wav")
        
        # Configure engine for file output
        self.tts_engine.setProperty('rate', 150)
        self.tts_engine.setProperty('volume', 0.9)
        
        # Save to file
        self.tts_engine.save_to_file(text, temp_path)
        self.tts_engine.runAndWait()
        
        # Convert to MP3 if needed
        if output_path.endswith('.mp3') and PYDUB_AVAILABLE:
            audio = AudioSegment.from_wav(temp_path)
            audio.export(output_path, format="mp3")
            os.remove(temp_path)  # Clean up temp file
        else:
            # Just rename the file
            os.rename(temp_path, output_path)
        
        logger.info(f"✅ pyttsx3 audio saved: {output_path}")
        return output_path
    
    def get_available_voices(self) -> List[dict]:
        """Get list of available voices"""
        voices_info = []
        
        if PYTTSX3_AVAILABLE and self.tts_engine:
            try:
                voices = self.tts_engine.getProperty('voices')
                for i, voice in enumerate(voices):
                    voices_info.append({
                        "id": voice.id,
                        "name": voice.name,
                        "languages": voice.languages,
                        "gender": voice.gender,
                        "age": voice.age,
                        "engine": "pyttsx3"
                    })
            except Exception as e:
                logger.warning(f"⚠️  Error getting pyttsx3 voices: {str(e)}")
        
        # Add gTTS languages
        gtts_languages = [
            {"id": "en", "name": "English", "languages": ["en"], "engine": "gtts"},
            {"id": "es", "name": "Spanish", "languages": ["es"], "engine": "gtts"},
            {"id": "fr", "name": "French", "languages": ["fr"], "engine": "gtts"},
            {"id": "de", "name": "German", "languages": ["de"], "engine": "gtts"},
            {"id": "it", "name": "Italian", "languages": ["it"], "engine": "gtts"},
            {"id": "pt", "name": "Portuguese", "languages": ["pt"], "engine": "gtts"},
            {"id": "ru", "name": "Russian", "languages": ["ru"], "engine": "gtts"},
            {"id": "ja", "name": "Japanese", "languages": ["ja"], "engine": "gtts"},
            {"id": "ko", "name": "Korean", "languages": ["ko"], "engine": "gtts"},
            {"id": "zh", "name": "Chinese", "languages": ["zh"], "engine": "gtts"},
        ]
        voices_info.extend(gtts_languages)
        
        return voices_info
    
    def get_audio_duration(self, audio_path: str) -> float:
        """Get duration of audio file in seconds"""
        try:
            # Use MoviePy for consistency with video processing
            if MOVIEPY_AVAILABLE:
                from moviepy.editor import AudioFileClip
                audio = AudioFileClip(audio_path)
                duration = audio.duration
                audio.close()
                return duration
            elif PYDUB_AVAILABLE:
                audio = AudioSegment.from_file(audio_path)
                return len(audio) / 1000.0  # Convert milliseconds to seconds
            else:
                # Fallback: estimate based on file size (rough approximation)
                file_size = os.path.getsize(audio_path)
                # Rough estimate: 1KB per second for MP3
                return file_size / 1024.0
        except Exception as e:
            logger.warning(f"⚠️  Could not get audio duration: {str(e)}")
            return 0.0
    
    def adjust_audio_speed(self, input_path: str, output_path: str, speed: float = 1.0) -> str:
        """Adjust audio playback speed"""
        if not PYDUB_AVAILABLE:
            logger.warning("⚠️  pydub not available for audio speed adjustment")
            return input_path
        
        try:
            logger.info(f"🎵 Adjusting audio speed to {speed}x...")
            audio = AudioSegment.from_file(input_path)
            
            # Adjust speed
            new_audio = audio.speedup(playback_speed=speed)
            
            # Save adjusted audio
            new_audio.export(output_path, format="mp3")
            
            logger.info(f"✅ Audio speed adjusted: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"❌ Error adjusting audio speed: {str(e)}")
            return input_path
    
    def combine_audio_files(self, audio_files: List[str], output_path: str) -> str:
        """Combine multiple audio files into one"""
        if not PYDUB_AVAILABLE:
            logger.warning("⚠️  pydub not available for audio combination")
            return audio_files[0] if audio_files else ""
        
        try:
            logger.info(f"🎵 Combining {len(audio_files)} audio files...")
            
            combined = AudioSegment.empty()
            for audio_file in audio_files:
                if os.path.exists(audio_file):
                    audio = AudioSegment.from_file(audio_file)
                    combined += audio
                    logger.info(f"📁 Added: {os.path.basename(audio_file)}")
            
            # Export combined audio
            combined.export(output_path, format="mp3")
            
            logger.info(f"✅ Combined audio saved: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"❌ Error combining audio files: {str(e)}")
            return audio_files[0] if audio_files else ""
    
    def cleanup_temp_audio(self):
        """Clean up temporary audio files"""
        try:
            for file in self.temp_dir.glob("temp_*.wav"):
                file.unlink()
            for file in self.temp_dir.glob("temp_*.mp3"):
                file.unlink()
            logger.info("🧹 Cleaned up temporary audio files")
        except Exception as e:
            logger.warning(f"⚠️  Error cleaning up temp audio files: {str(e)}")
