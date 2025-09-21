from pydantic import BaseModel, HttpUrl, Field
from typing import List, Optional, Dict, Tuple
from enum import Enum

class VideoType(str, Enum):
    SLIDESHOW = "slideshow"
    SEQUENCE = "sequence"
    STATIC = "static"
    KEN_BURNS = "ken_burns"
    ZOOM = "zoom"
    MOTION = "motion"
    TEXT_OVERLAY = "text_overlay"
    AUDIO = "audio"
    ADVANCED_TRANSITIONS = "advanced_transitions"
    YOUTUBE_SHORTS = "youtube_shorts"

class ZoomType(str, Enum):
    ZOOM_IN = "zoom_in"
    ZOOM_OUT = "zoom_out"
    ZOOM_IN_OUT = "zoom_in_out"

class MotionType(str, Enum):
    SLIDE_LEFT = "slide_left"
    SLIDE_RIGHT = "slide_right"
    SLIDE_UP = "slide_up"
    SLIDE_DOWN = "slide_down"
    BOUNCE = "bounce"
    ROTATE = "rotate"

class TransitionType(str, Enum):
    WIPE = "wipe"
    CIRCLE = "circle"
    SPIRAL = "spiral"

class VideoStatus(str, Enum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class VideoRequest(BaseModel):
    image_paths: List[str] = Field(
        ..., 
        description="List of image paths (local paths or URLs)",
        min_items=1,
        example=["https://example.com/image1.jpg", "/path/to/local/image2.jpg"]
    )
    transcript: Optional[str] = Field(
        None, 
        description="Video transcript or description (optional)",
        example="This is a beautiful landscape video showing mountains and lakes."
    )
    fps: int = Field(
        30, 
        description="Frames per second for the video",
        ge=1, 
        le=60
    )
    duration_per_image: float = Field(
        2.0, 
        description="Duration for each image in seconds",
        ge=0.1, 
        le=10.0
    )
    video_type: VideoType = Field(
        VideoType.SLIDESHOW, 
        description="Type of video to create"
    )

class VideoResponse(BaseModel):
    video_id: str = Field(
        ..., 
        description="Unique identifier for the video"
    )
    status: VideoStatus = Field(
        ..., 
        description="Current status of video creation"
    )
    message: str = Field(
        ..., 
        description="Status message"
    )
    output_path: str = Field(
        ..., 
        description="Path where the video will be saved"
    )

class VideoInfo(BaseModel):
    filename: str = Field(..., description="Video filename")
    size: int = Field(..., description="File size in bytes")
    created: float = Field(..., description="Creation timestamp")

class VideoListResponse(BaseModel):
    videos: List[VideoInfo] = Field(..., description="List of created videos")

class TextOverlay(BaseModel):
    text: str = Field(..., description="Text to overlay")
    position: Tuple[int, int] = Field((100, 100), description="Position (x, y)")
    color: Tuple[int, int, int] = Field((255, 255, 255), description="Text color (B, G, R)")
    size: int = Field(50, description="Font size")
    thickness: int = Field(2, description="Text thickness")

class AdvancedVideoRequest(BaseModel):
    image_paths: List[str] = Field(
        ..., 
        description="List of image paths (local paths or URLs)",
        min_items=1
    )
    transcript: Optional[str] = Field(
        None, 
        description="Video transcript or description (optional)"
    )
    fps: int = Field(30, description="Frames per second", ge=1, le=60)
    duration_per_image: float = Field(2.0, description="Duration for each image in seconds", ge=0.1, le=10.0)
    video_type: VideoType = Field(VideoType.SLIDESHOW, description="Type of video to create")
    
    # Advanced parameters
    zoom_type: Optional[ZoomType] = Field(None, description="Zoom effect type (for zoom videos)")
    motion_type: Optional[MotionType] = Field(None, description="Motion effect type (for motion videos)")
    transition_type: Optional[TransitionType] = Field(None, description="Transition type (for advanced transitions)")
    text_overlays: Optional[List[TextOverlay]] = Field(None, description="Text overlays for each image")
    audio_path: Optional[str] = Field(None, description="Path to audio file (for audio videos)")

class YouTubeShortsRequest(BaseModel):
    image_paths: List[str] = Field(..., description="List of image paths or URLs")
    video_type: str = Field("zoom_in", description="Video type: zoom_in, slideshow, ken_burns, static")
    duration_per_image: float = Field(3.0, ge=0.5, le=10.0, description="Duration per image in seconds")
    fps: int = Field(30, ge=15, le=60, description="Frames per second")
    max_duration: float = Field(60.0, ge=1.0, le=60.0, description="Maximum video duration in seconds (YouTube Shorts limit)")

class VoiceVideoRequest(BaseModel):
    image_paths: List[str] = Field(..., description="List of image paths or URLs")
    transcript: str = Field(..., description="Text transcript for voice narration")
    video_type: str = Field("slideshow", description="Video type: slideshow, zoom_in, ken_burns")
    duration_per_image: float = Field(3.0, ge=0.5, le=120.0, description="Duration per image in seconds (can be adjusted to match audio)")
    fps: int = Field(30, ge=15, le=60, description="Frames per second")
    voice_type: str = Field("gtts", description="Voice type: gtts, pyttsx3")
    language: str = Field("en", description="Language code (en, es, fr, de, etc.)")
    slow_speech: bool = Field(False, description="Whether to speak slowly")

class VoiceYouTubeShortsRequest(BaseModel):
    image_paths: List[str] = Field(..., description="List of image paths or URLs")
    transcript: str = Field(..., description="Text transcript for voice narration")
    video_type: str = Field("zoom_in", description="Video type: zoom_in, slideshow, ken_burns, static")
    duration_per_image: float = Field(3.0, ge=0.5, le=60.0, description="Duration per image in seconds (can be adjusted to match audio, max 60s for YouTube Shorts)")
    fps: int = Field(30, ge=15, le=60, description="Frames per second")
    voice_type: str = Field("gtts", description="Voice type: gtts, pyttsx3")
    language: str = Field("en", description="Language code (en, es, fr, de, etc.)")
    slow_speech: bool = Field(False, description="Whether to speak slowly")
    max_duration: float = Field(60.0, ge=1.0, le=60.0, description="Maximum video duration in seconds (YouTube Shorts limit)")

class VoiceYouTubeLongRequest(BaseModel):
    image_paths: List[str] = Field(..., description="List of image paths or URLs")
    transcript: str = Field(..., description="Text transcript for voice narration")
    video_type: str = Field("zoom_in", description="Video type: zoom_in, slideshow, ken_burns, static")
    duration_per_image: float = Field(3.0, ge=0.5, le=300.0, description="Duration per image in seconds (can be adjusted to match audio, max 300s for YouTube Long)")
    fps: int = Field(30, ge=15, le=60, description="Frames per second")
    voice_type: str = Field("gtts", description="Voice type: gtts, pyttsx3")
    language: str = Field("en", description="Language code (en, es, fr, de, etc.)")
    slow_speech: bool = Field(False, description="Whether to speak slowly")
    max_duration: float = Field(300.0, ge=1.0, le=300.0, description="Maximum video duration in seconds (YouTube Long format limit)")

class VideoCombinationRequest(BaseModel):
    video_sequence: Dict[str, str] = Field(..., description="Dictionary with sequence order as key and video ID as value (e.g., {'1': 'video-id-1', '2': 'video-id-2'})")
    transition_duration: float = Field(0.5, ge=0.0, le=2.0, description="Duration of transition between videos in seconds")
    output_format: str = Field("mp4", description="Output video format")
    fps: int = Field(30, ge=15, le=60, description="Frames per second for output video")

class ErrorResponse(BaseModel):
    detail: str = Field(..., description="Error message")
