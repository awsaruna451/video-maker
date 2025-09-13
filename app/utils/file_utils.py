"""
File utility functions
"""
import os
import shutil
import tempfile
from pathlib import Path
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)

def ensure_directory_exists(directory: Path) -> None:
    """Ensure directory exists, create if it doesn't"""
    directory.mkdir(parents=True, exist_ok=True)

def get_file_extension(file_path: str) -> str:
    """Get file extension from file path"""
    return Path(file_path).suffix.lower().lstrip('.')

def is_supported_image_format(file_path: str, supported_formats: List[str]) -> bool:
    """Check if file is a supported image format"""
    extension = get_file_extension(file_path)
    return extension in supported_formats

def is_supported_audio_format(file_path: str, supported_formats: List[str]) -> bool:
    """Check if file is a supported audio format"""
    extension = get_file_extension(file_path)
    return extension in supported_formats

def get_file_size(file_path: str) -> int:
    """Get file size in bytes"""
    try:
        return os.path.getsize(file_path)
    except OSError:
        return 0

def cleanup_temp_files(temp_dir: Path) -> None:
    """Clean up temporary files in directory"""
    try:
        if temp_dir.exists():
            for file_path in temp_dir.iterdir():
                if file_path.is_file() and file_path.name.startswith("temp_"):
                    file_path.unlink()
                    logger.info(f"Cleaned up temp file: {file_path}")
    except Exception as e:
        logger.warning(f"Error cleaning up temp files: {str(e)}")

def create_temp_file(suffix: str = "", prefix: str = "temp_") -> str:
    """Create a temporary file and return its path"""
    temp_file = tempfile.NamedTemporaryFile(
        suffix=suffix, 
        prefix=prefix, 
        delete=False
    )
    temp_file.close()
    return temp_file.name

def move_file(source: str, destination: str) -> bool:
    """Move file from source to destination"""
    try:
        shutil.move(source, destination)
        return True
    except Exception as e:
        logger.error(f"Error moving file from {source} to {destination}: {str(e)}")
        return False

def copy_file(source: str, destination: str) -> bool:
    """Copy file from source to destination"""
    try:
        shutil.copy2(source, destination)
        return True
    except Exception as e:
        logger.error(f"Error copying file from {source} to {destination}: {str(e)}")
        return False
