"""
Validation utility functions
"""
import re
from typing import List, Optional
from urllib.parse import urlparse

def is_valid_url(url: str) -> bool:
    """Check if string is a valid URL"""
    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except Exception:
        return False

def is_valid_image_url(url: str) -> bool:
    """Check if URL points to an image"""
    if not is_valid_url(url):
        return False
    
    # Check for common image extensions
    image_extensions = ['.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.gif', '.webp']
    url_lower = url.lower()
    
    # If URL has image extension, it's valid
    if any(ext in url_lower for ext in image_extensions):
        return True
    
    # For URLs without extensions (like picsum.photos), assume they're valid
    # Common image hosting services
    image_services = ['picsum.photos', 'unsplash.com', 'images.unsplash.com', 'via.placeholder.com', 'placeholder.com']
    if any(service in url_lower for service in image_services):
        return True
    
    # If no extension and not a known service, assume it's valid (let the download attempt determine)
    return True

def validate_image_paths(image_paths: List[str]) -> List[str]:
    """Validate and filter image paths"""
    valid_paths = []
    
    for path in image_paths:
        if is_valid_url(path):
            if is_valid_image_url(path):
                valid_paths.append(path)
        else:
            # Local file path
            if path and len(path.strip()) > 0:
                valid_paths.append(path)
    
    return valid_paths

def validate_duration(duration: float, min_val: float = 0.1, max_val: float = 10.0) -> bool:
    """Validate duration value"""
    return min_val <= duration <= max_val

def validate_fps(fps: int, min_val: int = 1, max_val: int = 60) -> bool:
    """Validate FPS value"""
    return min_val <= fps <= max_val

def sanitize_filename(filename: str) -> str:
    """Sanitize filename by removing invalid characters"""
    # Remove or replace invalid characters
    sanitized = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # Remove multiple underscores
    sanitized = re.sub(r'_+', '_', sanitized)
    # Remove leading/trailing underscores
    sanitized = sanitized.strip('_')
    
    return sanitized if sanitized else "unnamed"
