"""
Video creation API endpoints
"""
from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import List, Dict
import uuid
import os
import asyncio
from datetime import datetime

from app.models.schemas import (
    VideoRequest, VideoResponse, VideoStatus, 
    AdvancedVideoRequest, TextOverlay, YouTubeShortsRequest,
    VoiceVideoRequest, VoiceYouTubeShortsRequest, VoiceYouTubeLongRequest, VideoCombinationRequest
)
from app.services.video_service import VideoService
from app.core.config import OUTPUT_DIR
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["video"])

# Initialize video service
video_service = VideoService()

# In-memory status tracking (in production, use Redis or database)
video_statuses: Dict[str, Dict] = {}

def update_video_status(video_id: str, status: str, message: str = "", progress: int = 0):
    """Update video creation status"""
    video_statuses[video_id] = {
        "status": status,
        "message": message,
        "progress": progress,
        "updated_at": datetime.now().isoformat()
    }

@router.get("/video/{video_id}/status")
async def get_video_status(video_id: str):
    """
    Get the status of video creation
    """
    if video_id not in video_statuses:
        raise HTTPException(status_code=404, detail="Video not found")
    
    status_info = video_statuses[video_id]
    
    # Check if video file exists (completed)
    possible_names = [
        f"{video_id}.mp4",
        f"{video_id}_slideshow.mp4",
        f"{video_id}_static.mp4",
        f"{video_id}_ken_burns.mp4",
        f"{video_id}_zoom.mp4",
        f"{video_id}_motion.mp4",
        f"{video_id}_text_overlay.mp4",
        f"{video_id}_audio.mp4",
        f"{video_id}_advanced_transitions.mp4",
        f"{video_id}_voice.mp4",
        f"{video_id}_voice_shorts.mp4",
        f"{video_id}_voice_long.mp4",
        f"{video_id}_shorts.mp4",
        f"{video_id}_combined.mp4"
    ]
    
    # Check if video file exists
    video_exists = False
    for filename in possible_names:
        video_path = OUTPUT_DIR / filename
        if video_path.exists():
            video_exists = True
            # Update status to completed if file exists
            if status_info["status"] == "processing":
                update_video_status(video_id, "completed", "Video creation completed successfully", 100)
            break
    
    # Return current status
    current_status = video_statuses[video_id]
    return {
        "video_id": video_id,
        "status": current_status["status"],
        "message": current_status["message"],
        "progress": current_status["progress"],
        "updated_at": current_status["updated_at"],
        "video_ready": video_exists
    }

@router.post("/create-video", response_model=VideoResponse)
async def create_video(request: VideoRequest, background_tasks: BackgroundTasks):
    """
    Create a video from images and transcript
    """
    try:
        # Generate unique video ID
        video_id = str(uuid.uuid4())
        output_filename = f"{video_id}.mp4"
        output_path = os.path.join(OUTPUT_DIR, output_filename)
        
        # Add task to background tasks
        background_tasks.add_task(
            video_service.create_video_from_images_and_transcript,
            request.image_paths,
            request.transcript,
            output_path,
            request.fps,
            request.duration_per_image,
            request.video_type
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="Video creation started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create-slideshow", response_model=VideoResponse)
async def create_slideshow(request: VideoRequest, background_tasks: BackgroundTasks):
    """
    Create a slideshow video with transitions
    """
    try:
        video_id = str(uuid.uuid4())
        output_filename = f"{video_id}_slideshow.mp4"
        output_path = os.path.join(OUTPUT_DIR, output_filename)
        
        background_tasks.add_task(
            video_service.create_slideshow_video,
            request.image_paths,
            output_path,
            request.duration_per_image,
            request.fps
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="Slideshow creation started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create-static-video", response_model=VideoResponse)
async def create_static_video(request: VideoRequest, background_tasks: BackgroundTasks):
    """
    Create a static video from a single image
    """
    try:
        if len(request.image_paths) != 1:
            raise HTTPException(status_code=400, detail="Static video requires exactly one image")
        
        video_id = str(uuid.uuid4())
        output_filename = f"{video_id}_static.mp4"
        output_path = os.path.join(OUTPUT_DIR, output_filename)
        
        background_tasks.add_task(
            video_service.create_static_video,
            request.image_paths[0],
            output_path,
            request.duration_per_image,
            request.fps
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="Static video creation started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create-ken-burns", response_model=VideoResponse)
async def create_ken_burns_video(request: AdvancedVideoRequest, background_tasks: BackgroundTasks):
    """
    Create Ken Burns effect video with zoom and pan animations
    """
    try:
        video_id = str(uuid.uuid4())
        output_filename = f"{video_id}_ken_burns.mp4"
        output_path = os.path.join(OUTPUT_DIR, output_filename)
        
        background_tasks.add_task(
            video_service.create_ken_burns_video,
            request.image_paths,
            output_path,
            request.duration_per_image,
            request.fps
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="Ken Burns video creation started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create-zoom-video", response_model=VideoResponse)
async def create_zoom_video(request: AdvancedVideoRequest, background_tasks: BackgroundTasks):
    """
    Create zoom effect video (zoom in, zoom out, or zoom in-out)
    """
    try:
        video_id = str(uuid.uuid4())
        output_filename = f"{video_id}_zoom.mp4"
        output_path = os.path.join(OUTPUT_DIR, output_filename)
        
        zoom_type = request.zoom_type.value if request.zoom_type else "zoom_in"
        
        background_tasks.add_task(
            video_service.create_zoom_video,
            request.image_paths,
            output_path,
            zoom_type,
            request.duration_per_image,
            request.fps
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="Zoom video creation started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create-motion-video", response_model=VideoResponse)
async def create_motion_video(request: AdvancedVideoRequest, background_tasks: BackgroundTasks):
    """
    Create video with motion effects (slide, bounce, rotate)
    """
    try:
        video_id = str(uuid.uuid4())
        output_filename = f"{video_id}_motion.mp4"
        output_path = os.path.join(OUTPUT_DIR, output_filename)
        
        motion_type = request.motion_type.value if request.motion_type else "slide_left"
        
        background_tasks.add_task(
            video_service.create_motion_video,
            request.image_paths,
            output_path,
            motion_type,
            request.duration_per_image,
            request.fps
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="Motion video creation started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create-text-overlay-video", response_model=VideoResponse)
async def create_text_overlay_video(request: AdvancedVideoRequest, background_tasks: BackgroundTasks):
    """
    Create video with text overlays on images
    """
    try:
        video_id = str(uuid.uuid4())
        output_filename = f"{video_id}_text_overlay.mp4"
        output_path = os.path.join(OUTPUT_DIR, output_filename)
        
        # Convert TextOverlay objects to dictionaries
        text_overlays = []
        if request.text_overlays:
            for overlay in request.text_overlays:
                text_overlays.append({
                    "text": overlay.text,
                    "position": overlay.position,
                    "color": overlay.color,
                    "size": overlay.size,
                    "thickness": overlay.thickness
                })
        
        background_tasks.add_task(
            video_service.create_text_overlay_video,
            request.image_paths,
            output_path,
            text_overlays,
            request.duration_per_image,
            request.fps
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="Text overlay video creation started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create-audio-video", response_model=VideoResponse)
async def create_audio_video(request: AdvancedVideoRequest, background_tasks: BackgroundTasks):
    """
    Create video with background audio
    """
    try:
        video_id = str(uuid.uuid4())
        output_filename = f"{video_id}_audio.mp4"
        output_path = os.path.join(OUTPUT_DIR, output_filename)
        
        background_tasks.add_task(
            video_service.create_audio_video,
            request.image_paths,
            output_path,
            request.audio_path,
            request.duration_per_image,
            request.fps
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="Audio video creation started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create-advanced-transitions", response_model=VideoResponse)
async def create_advanced_transitions_video(request: AdvancedVideoRequest, background_tasks: BackgroundTasks):
    """
    Create video with advanced transition effects
    """
    try:
        video_id = str(uuid.uuid4())
        output_filename = f"{video_id}_advanced_transitions.mp4"
        output_path = os.path.join(OUTPUT_DIR, output_filename)
        
        transition_type = request.transition_type.value if request.transition_type else "wipe"
        
        background_tasks.add_task(
            video_service.create_advanced_transitions_video,
            request.image_paths,
            output_path,
            transition_type,
            request.duration_per_image,
            request.fps
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="Advanced transitions video creation started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create-youtube-shorts", response_model=VideoResponse)
async def create_youtube_shorts(request: YouTubeShortsRequest, background_tasks: BackgroundTasks):
    """
    Create YouTube Shorts format video (9:16 aspect ratio, vertical)
    """
    try:
        video_id = str(uuid.uuid4())
        output_path = str(OUTPUT_DIR / f"{video_id}_shorts.mp4")
        
        # Add background task for video creation
        background_tasks.add_task(
            video_service.create_youtube_shorts_video,
            request.image_paths,
            output_path,
            request.video_type,
            request.duration_per_image,
            request.fps,
            request.max_duration
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="YouTube Shorts video creation started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create-voice-video", response_model=VideoResponse)
async def create_voice_video(request: VoiceVideoRequest, background_tasks: BackgroundTasks):
    """
    Create video with voice narration from transcript
    """
    try:
        video_id = str(uuid.uuid4())
        output_path = str(OUTPUT_DIR / f"{video_id}_voice.mp4")
        
        # Initialize status tracking
        update_video_status(video_id, "processing", "Voice video creation started", 0)
        
        # Add background task for video creation
        background_tasks.add_task(
            _create_voice_video_task,
            video_id,
            request.image_paths,
            request.transcript,
            output_path,
            request.video_type,
            request.duration_per_image,
            request.fps,
            request.voice_type,
            request.language,
            request.slow_speech
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="Voice video creation started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create-voice-youtube-shorts", response_model=VideoResponse)
async def create_voice_youtube_shorts(request: VoiceYouTubeShortsRequest, background_tasks: BackgroundTasks):
    """
    Create YouTube Shorts with voice narration from transcript
    """
    try:
        video_id = str(uuid.uuid4())
        output_path = str(OUTPUT_DIR / f"{video_id}_voice_shorts.mp4")
        
        # Initialize status tracking
        update_video_status(video_id, "processing", "Voice YouTube Shorts creation started", 0)
        
        # Add background task for video creation
        background_tasks.add_task(
            _create_voice_youtube_shorts_task,
            video_id,
            request.image_paths,
            request.transcript,
            output_path,
            request.video_type,
            request.duration_per_image,
            request.fps,
            request.voice_type,
            request.language,
            request.slow_speech,
            request.max_duration
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="Voice YouTube Shorts creation started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create-voice-youtube-long", response_model=VideoResponse)
async def create_voice_youtube_long(request: VoiceYouTubeLongRequest, background_tasks: BackgroundTasks):
    """
    Create YouTube Long format video with voice narration from transcript
    """
    try:
        video_id = str(uuid.uuid4())
        output_path = str(OUTPUT_DIR / f"{video_id}_voice_long.mp4")
        
        # Initialize status tracking
        update_video_status(video_id, "processing", "Voice YouTube Long creation started", 0)
        
        # Add background task for video creation
        background_tasks.add_task(
            _create_voice_youtube_long_task,
            video_id,
            request.image_paths,
            request.transcript,
            output_path,
            request.video_type,
            request.duration_per_image,
            request.fps,
            request.voice_type,
            request.language,
            request.slow_speech,
            request.max_duration
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="Voice YouTube Long creation started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/combine-videos", response_model=VideoResponse)
async def combine_videos(request: VideoCombinationRequest, background_tasks: BackgroundTasks):
    """
    Combine multiple videos into one video in sequence order
    """
    try:
        # Generate unique video ID for the combined video
        video_id = str(uuid.uuid4())
        output_path = str(OUTPUT_DIR / f"{video_id}_combined.mp4")
        
        # Update status
        update_video_status(video_id, "processing", "Video combination started", 0)
        
        # Add background task for video combination
        background_tasks.add_task(
            _combine_videos_task,
            video_id,
            request.video_sequence,
            output_path,
            request.transition_duration,
            request.fps
        )
        
        return VideoResponse(
            video_id=video_id,
            status="processing",
            message="Video combination started",
            output_path=output_path
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

async def _combine_videos_task(video_id: str, video_sequence: Dict[str, str], output_path: str, transition_duration: float, fps: int):
    """
    Background task for combining videos
    """
    try:
        update_video_status(video_id, "processing", "Loading videos...", 10)
        
        # Combine videos
        video_service.combine_videos(video_sequence, output_path, transition_duration, fps)
        
        # Update status to completed
        update_video_status(video_id, "completed", "Video combination completed successfully", 100)
        
    except Exception as e:
        # Update status to failed
        update_video_status(video_id, "failed", f"Video combination failed: {str(e)}", 0)
        logger.error(f"❌ Video combination failed for {video_id}: {str(e)}")

async def _create_voice_video_task(video_id: str, image_paths: List[str], transcript: str, output_path: str, 
                                  video_type: str, duration_per_image: float, fps: int, voice_type: str, 
                                  language: str, slow_speech: bool):
    """
    Background task for creating voice video
    """
    try:
        update_video_status(video_id, "processing", "Generating voice audio...", 20)
        
        # Create voice video
        video_service.create_voice_video(
            image_paths, transcript, output_path, video_type, duration_per_image, 
            fps, voice_type, language, slow_speech
        )
        
        # Update status to completed
        update_video_status(video_id, "completed", "Voice video creation completed successfully", 100)
        
    except Exception as e:
        # Update status to failed
        update_video_status(video_id, "failed", f"Voice video creation failed: {str(e)}", 0)
        logger.error(f"❌ Voice video creation failed for {video_id}: {str(e)}")

async def _create_voice_youtube_shorts_task(video_id: str, image_paths: List[str], transcript: str, output_path: str,
                                           video_type: str, duration_per_image: float, fps: int, voice_type: str,
                                           language: str, slow_speech: bool, max_duration: float):
    """
    Background task for creating voice YouTube Shorts
    """
    try:
        update_video_status(video_id, "processing", "Generating voice audio...", 20)
        
        # Create voice YouTube Shorts
        video_service.create_voice_youtube_shorts(
            image_paths, transcript, output_path, video_type, duration_per_image,
            fps, voice_type, language, slow_speech, max_duration
        )
        
        # Update status to completed
        update_video_status(video_id, "completed", "Voice YouTube Shorts creation completed successfully", 100)
        
    except Exception as e:
        # Update status to failed
        update_video_status(video_id, "failed", f"Voice YouTube Shorts creation failed: {str(e)}", 0)
        logger.error(f"❌ Voice YouTube Shorts creation failed for {video_id}: {str(e)}")

async def _create_voice_youtube_long_task(video_id: str, image_paths: List[str], transcript: str, output_path: str,
                                         video_type: str, duration_per_image: float, fps: int, voice_type: str,
                                         language: str, slow_speech: bool, max_duration: float):
    """
    Background task for creating voice YouTube Long
    """
    try:
        update_video_status(video_id, "processing", "Generating voice audio...", 20)
        
        # Create voice YouTube Long in a thread pool to avoid blocking the event loop
        await asyncio.to_thread(
            video_service.create_voice_youtube_long,
            image_paths, transcript, output_path, video_type, duration_per_image,
            fps, voice_type, language, slow_speech, max_duration
        )
        
        # Update status to completed
        update_video_status(video_id, "completed", "Voice YouTube Long creation completed successfully", 100)
        
    except Exception as e:
        # Update status to failed
        update_video_status(video_id, "failed", f"Voice YouTube Long creation failed: {str(e)}", 0)
        logger.error(f"❌ Voice YouTube Long creation failed for {video_id}: {str(e)}")
