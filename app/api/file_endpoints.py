"""
File management API endpoints
"""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
import os
import shutil
import asyncio
import aiofiles
import mmap
from pathlib import Path
from typing import Dict, Optional

from app.core.config import OUTPUT_DIR

router = APIRouter(prefix="/api/v1", tags=["files"])

# File cache to avoid repeated file system lookups
_file_cache: Dict[str, str] = {}
_cache_lock = asyncio.Lock()

async def _find_video_file_cached(video_id: str) -> Optional[str]:
    """Find video file with caching for better performance"""
    async with _cache_lock:
        if video_id in _file_cache:
            cached_path = _file_cache[video_id]
            if Path(cached_path).exists():
                return cached_path
            else:
                # Remove stale cache entry
                del _file_cache[video_id]
    
    # File not in cache or stale, search for it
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
    
    for filename in possible_names:
        video_path = OUTPUT_DIR / filename
        if video_path.exists():
            async with _cache_lock:
                _file_cache[video_id] = str(video_path)
            return str(video_path)
    
    return None

async def _stream_file_async(file_path: str, chunk_size: int = 65536):
    """Async file streaming with configurable chunk size"""
    async with aiofiles.open(file_path, 'rb') as file:
        while True:
            chunk = await file.read(chunk_size)
            if not chunk:
                break
            yield chunk

def _stream_file_mmap(file_path: str, chunk_size: int = 1048576):
    """Memory-mapped file streaming for maximum performance"""
    with open(file_path, 'rb') as file:
        with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as mmapped_file:
            offset = 0
            file_size = len(mmapped_file)
            
            while offset < file_size:
                end_offset = min(offset + chunk_size, file_size)
                chunk = mmapped_file[offset:end_offset]
                yield chunk
                offset = end_offset

@router.get("/test")
async def test_route():
    """Test route to verify file router is working"""
    return {"message": "File router is working"}

@router.api_route("/video/{video_id}", methods=["GET", "HEAD"])
async def get_video(video_id: str):
    """
    Download the created video (original route for backward compatibility)
    """
    return await download_video(video_id)

@router.api_route("/download/{video_id}", methods=["GET", "HEAD"])
async def download_video(video_id: str):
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
        f"{video_id}_voice_long.mp4",
        f"{video_id}_shorts.mp4",
        f"{video_id}_combined.mp4"
    ]
    
    for filename in possible_names:
        video_path = OUTPUT_DIR / filename
        if video_path.exists():
            # Use StreamingResponse with optimized chunk size for better n8n performance
            def iterfile():
                with open(video_path, mode="rb") as file_like:
                    while True:
                        chunk = file_like.read(16384)  # 16KB chunks for faster n8n downloads
                        if not chunk:
                            break
                        yield chunk
            
            # Get file size for Content-Length header
            file_size = video_path.stat().st_size
            
            return StreamingResponse(
                iterfile(),
                media_type="video/mp4",
                headers={
                    "Content-Disposition": f"attachment; filename={filename}",
                    "Accept-Ranges": "bytes",
                    "Content-Length": str(file_size),
                    "Cache-Control": "public, max-age=3600",  # Cache for 1 hour
                    "Connection": "keep-alive",  # Keep connection alive for large files
                    "X-Accel-Buffering": "no",  # Disable nginx buffering for faster streaming
                    "X-Content-Type-Options": "nosniff"  # Prevent MIME type sniffing
                }
            )
    raise HTTPException(status_code=404, detail="Video not found")

@router.api_route("/video/{video_id}/stream", methods=["GET", "HEAD"])
async def stream_video_optimized(video_id: str):
    """
    Optimized video streaming endpoint for n8n and other automation tools
    Uses async file operations and caching for better performance
    """
    # Find video file using cache
    video_path = await _find_video_file_cached(video_id)
    if not video_path:
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Get file size for Content-Length header
    file_size = Path(video_path).stat().st_size
    filename = Path(video_path).name
    
    return StreamingResponse(
        _stream_file_async(video_path, chunk_size=65536),  # 64KB chunks for better performance
        media_type="application/octet-stream",
        headers={
            "Accept-Ranges": "bytes",
            "Content-Length": str(file_size),
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-Content-Type-Options": "nosniff",
            "X-File-Size": str(file_size),
            "X-File-Name": filename,
            "X-Chunk-Size": "65536"
        }
    )

@router.api_route("/video/{video_id}/stream-fast", methods=["GET", "HEAD"])
async def stream_video_ultra_fast(video_id: str):
    """
    Ultra-fast streaming endpoint with maximum chunk size
    Best for large files and high-speed downloads
    """
    video_path = await _find_video_file_cached(video_id)
    if not video_path:
        raise HTTPException(status_code=404, detail="Video not found")
    
    file_size = Path(video_path).stat().st_size
    filename = Path(video_path).name
    
    return StreamingResponse(
        _stream_file_async(video_path, chunk_size=131072),  # 128KB chunks for maximum speed
        media_type="application/octet-stream",
        headers={
            "Accept-Ranges": "bytes",
            "Content-Length": str(file_size),
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-Content-Type-Options": "nosniff",
            "X-File-Size": str(file_size),
            "X-File-Name": filename,
            "X-Chunk-Size": "131072"
        }
    )

@router.api_route("/video/{video_id}/stream-range", methods=["GET", "HEAD"])
async def stream_video_with_range(video_id: str, request: Request):
    """
    Streaming endpoint with range request support
    Allows partial content downloads and resumable downloads
    """
    video_path = await _find_video_file_cached(video_id)
    if not video_path:
        raise HTTPException(status_code=404, detail="Video not found")
    
    file_size = Path(video_path).stat().st_size
    filename = Path(video_path).name
    
    # Parse range header
    range_header = request.headers.get('Range')
    if range_header:
        # Handle range requests
        range_match = range_header.replace('bytes=', '').split('-')
        start = int(range_match[0]) if range_match[0] else 0
        end = int(range_match[1]) if range_match[1] else file_size - 1
        
        # Ensure valid range
        start = max(0, start)
        end = min(file_size - 1, end)
        
        if start > end:
            raise HTTPException(status_code=416, detail="Range Not Satisfiable")
        
        # Stream partial content
        async def range_stream():
            async with aiofiles.open(video_path, 'rb') as file:
                await file.seek(start)
                remaining = end - start + 1
                while remaining > 0:
                    chunk_size = min(131072, remaining)  # 128KB chunks
                    chunk = await file.read(chunk_size)
                    if not chunk:
                        break
                    yield chunk
                    remaining -= len(chunk)
        
        content_length = end - start + 1
        return StreamingResponse(
            range_stream(),
            status_code=206,  # Partial Content
            media_type="application/octet-stream",
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Content-Length": str(content_length),
                "Accept-Ranges": "bytes",
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
                "X-Content-Type-Options": "nosniff",
                "X-File-Size": str(file_size),
                "X-File-Name": filename,
                "X-Chunk-Size": "131072"
            }
        )
    else:
        # No range header, stream full file
        return StreamingResponse(
            _stream_file_async(video_path, chunk_size=131072),
            media_type="application/octet-stream",
            headers={
                "Accept-Ranges": "bytes",
                "Content-Length": str(file_size),
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
                "X-Content-Type-Options": "nosniff",
                "X-File-Size": str(file_size),
                "X-File-Name": filename,
                "X-Chunk-Size": "131072"
            }
        )

@router.api_route("/video/{video_id}/bytes", methods=["GET", "HEAD"])
async def get_video_bytes(video_id: str):
    """
    Direct byte stream endpoint - returns raw bytes without any headers
    Best for direct binary data consumption
    """
    video_path = await _find_video_file_cached(video_id)
    if not video_path:
        raise HTTPException(status_code=404, detail="Video not found")
    
    file_size = Path(video_path).stat().st_size
    
    return StreamingResponse(
        _stream_file_async(video_path, chunk_size=262144),  # 256KB chunks for maximum speed
        media_type="application/octet-stream",
        headers={
            "Content-Length": str(file_size),
            "Content-Type": "application/octet-stream",
            "X-File-Size": str(file_size)
        }
    )

@router.api_route("/video/{video_id}/chunked", methods=["GET", "HEAD"])
async def get_video_chunked(video_id: str):
    """
    Chunked transfer encoding endpoint
    No Content-Length header, uses Transfer-Encoding: chunked
    Good for streaming when file size is unknown
    """
    video_path = await _find_video_file_cached(video_id)
    if not video_path:
        raise HTTPException(status_code=404, detail="Video not found")
    
    return StreamingResponse(
        _stream_file_async(video_path, chunk_size=131072),  # 128KB chunks
        media_type="application/octet-stream",
        headers={
            "Transfer-Encoding": "chunked",
            "Content-Type": "application/octet-stream",
            "Connection": "keep-alive"
        }
    )

@router.api_route("/video/{video_id}/raw", methods=["GET", "HEAD"])
async def get_video_raw(video_id: str):
    """
    Raw binary endpoint with minimal headers
    Fastest possible byte stream with no extra processing
    """
    video_path = await _find_video_file_cached(video_id)
    if not video_path:
        raise HTTPException(status_code=404, detail="Video not found")
    
    file_size = Path(video_path).stat().st_size
    
    return StreamingResponse(
        _stream_file_async(video_path, chunk_size=524288),  # 512KB chunks for maximum throughput
        media_type="application/octet-stream",
        headers={
            "Content-Length": str(file_size),
            "Content-Type": "application/octet-stream"
        }
    )

@router.api_route("/video/{video_id}/mmap", methods=["GET", "HEAD"])
async def get_video_mmap(video_id: str):
    """
    Memory-mapped streaming endpoint for maximum performance
    Uses memory mapping for fastest possible file access
    Best for very large files and maximum throughput
    """
    video_path = await _find_video_file_cached(video_id)
    if not video_path:
        raise HTTPException(status_code=404, detail="Video not found")
    
    file_size = Path(video_path).stat().st_size
    
    return StreamingResponse(
        _stream_file_mmap(video_path, chunk_size=2097152),  # 2MB chunks for maximum throughput
        media_type="application/octet-stream",
        headers={
            "Content-Length": str(file_size),
            "Content-Type": "application/octet-stream",
            "X-File-Size": str(file_size),
            "X-Streaming-Method": "memory-mapped"
        }
    )

@router.api_route("/video/{video_id}/n8n", methods=["GET", "HEAD"])
async def get_video_for_n8n(video_id: str):
    """
    Specialized endpoint optimized specifically for n8n
    Uses minimal headers and maximum compatibility
    """
    video_path = await _find_video_file_cached(video_id)
    if not video_path:
        raise HTTPException(status_code=404, detail="Video not found")
    
    file_size = Path(video_path).stat().st_size
    filename = Path(video_path).name
    
    # Use synchronous file reading for n8n compatibility
    def iterfile_n8n():
        with open(video_path, mode="rb") as file_like:
            while True:
                chunk = file_like.read(1048576)  # 1MB chunks for n8n
                if not chunk:
                    break
                yield chunk
    
    return StreamingResponse(
        iterfile_n8n(),
        media_type="application/octet-stream",
        headers={
            "Content-Length": str(file_size),
            "Content-Type": "application/octet-stream",
            "Content-Disposition": f"attachment; filename={filename}",
            "Accept-Ranges": "bytes",
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0"
        }
    )

@router.api_route("/video/{video_id}/direct", methods=["GET", "HEAD"])
async def get_video_direct(video_id: str):
    """
    Direct file response endpoint - fastest possible for n8n
    Uses FileResponse for maximum performance
    """
    video_path = await _find_video_file_cached(video_id)
    if not video_path:
        raise HTTPException(status_code=404, detail="Video not found")
    
    return FileResponse(
        path=video_path,
        media_type="application/octet-stream",
        filename=Path(video_path).name,
        headers={
            "Accept-Ranges": "bytes",
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0"
        }
    )

@router.api_route("/video/{video_id}/binary", methods=["GET", "HEAD"])
async def get_video_binary(video_id: str):
    """
    Simple binary endpoint with no extra headers
    Minimal response for maximum n8n compatibility
    """
    video_path = await _find_video_file_cached(video_id)
    if not video_path:
        raise HTTPException(status_code=404, detail="Video not found")
    
    file_size = Path(video_path).stat().st_size
    
    # Simple synchronous streaming
    def iterfile_simple():
        with open(video_path, mode="rb") as file_like:
            while True:
                chunk = file_like.read(2097152)  # 2MB chunks
                if not chunk:
                    break
                yield chunk
    
    return StreamingResponse(
        iterfile_simple(),
        media_type="application/octet-stream",
        headers={
            "Content-Length": str(file_size)
        }
    )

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
        f"{video_id}_voice_long.mp4",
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

@router.delete("/cleanup")
async def cleanup_all_files():
    """
    Delete all videos in the videos folder and all temporary files in the temp folder
    """
    try:
        # Get the base directory (parent of static directory)
        base_dir = OUTPUT_DIR.parent.parent  # Go up from static/videos to project root
        temp_dir = base_dir / "temp"
        
        deleted_files = {
            "videos": [],
            "temp_files": [],
            "total_deleted": 0
        }
        
        # Clean up videos directory
        if OUTPUT_DIR.exists():
            for file_path in OUTPUT_DIR.iterdir():
                if file_path.is_file() and not file_path.name.startswith('.'):
                    try:
                        file_path.unlink()  # Delete the file
                        deleted_files["videos"].append(file_path.name)
                        deleted_files["total_deleted"] += 1
                    except Exception as e:
                        print(f"Error deleting {file_path.name}: {e}")
        
        # Clean up temp directory
        if temp_dir.exists():
            for file_path in temp_dir.iterdir():
                if file_path.is_file() and not file_path.name.startswith('.'):
                    try:
                        file_path.unlink()  # Delete the file
                        deleted_files["temp_files"].append(file_path.name)
                        deleted_files["total_deleted"] += 1
                    except Exception as e:
                        print(f"Error deleting {file_path.name}: {e}")
        
        return {
            "status": "success",
            "message": f"Cleanup completed. Deleted {deleted_files['total_deleted']} files total.",
            "deleted_files": deleted_files,
            "videos_deleted": len(deleted_files["videos"]),
            "temp_files_deleted": len(deleted_files["temp_files"])
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Cleanup failed: {str(e)}")
