"""
File management API endpoints
"""
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
import os
from pathlib import Path

from app.core.config import OUTPUT_DIR

router = APIRouter(prefix="/api/v1", tags=["files"])

@router.get("/video/{video_id}")
async def get_video(video_id: str):
    """
    Download the created video
    """
    # Try different possible video file names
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
        f"{video_id}_shorts.mp4",
        f"{video_id}_combined.mp4"
    ]
    
    for filename in possible_names:
        video_path = OUTPUT_DIR / filename
        if video_path.exists():
            return FileResponse(
                path=str(video_path),
                media_type="video/mp4",
                filename=filename
            )
    
    raise HTTPException(status_code=404, detail="Video not found")

@router.get("/videos")
async def list_videos():
    """
    List all created videos
    """
    videos = []
    if OUTPUT_DIR.exists():
        for file_path in OUTPUT_DIR.iterdir():
            if file_path.is_file() and file_path.suffix == '.mp4':
                stat = file_path.stat()
                videos.append({
                    "filename": file_path.name,
                    "size": stat.st_size,
                    "created": stat.st_ctime,
                    "modified": stat.st_mtime
                })
    
    return {"videos": videos}

@router.delete("/video/{video_id}")
async def delete_video(video_id: str):
    """
    Delete a video
    """
    # Try different possible video file names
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
        f"{video_id}_shorts.mp4",
        f"{video_id}_combined.mp4"
    ]
    
    for filename in possible_names:
        video_path = OUTPUT_DIR / filename
        if video_path.exists():
            video_path.unlink()
            return {"message": f"Video {filename} deleted successfully"}
    
    raise HTTPException(status_code=404, detail="Video not found")

@router.get("/health")
async def health_check():
    """
    Health check endpoint
    """
    return {
        "status": "healthy",
        "output_directory": str(OUTPUT_DIR),
        "directory_exists": OUTPUT_DIR.exists()
    }
