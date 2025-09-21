"""
Application configuration settings
"""
import os
from pathlib import Path

# Base directory
BASE_DIR = Path(__file__).parent.parent

# API Settings
API_TITLE = "Video Maker API"
API_DESCRIPTION = "API to create videos from images and transcripts"
API_VERSION = "1.0.0"
API_HOST = "0.0.0.0"
API_PORT = 8000

# Video Settings
DEFAULT_FPS = 30
DEFAULT_DURATION_PER_IMAGE = 2.0
MIN_DURATION_PER_IMAGE = 0.1
MAX_DURATION_PER_IMAGE = 10.0
DEFAULT_VIDEO_WIDTH = 1920
DEFAULT_VIDEO_HEIGHT = 1080

# YouTube Shorts Settings (9:16 aspect ratio)
SHORTS_VIDEO_WIDTH = 1080
SHORTS_VIDEO_HEIGHT = 1920
SHORTS_MAX_DURATION = 60.0  # YouTube Shorts max duration
SHORTS_DEFAULT_DURATION_PER_IMAGE = 3.0  # Longer per image for shorts

# YouTube Long Settings (16:9 aspect ratio)
LONG_VIDEO_WIDTH = 1920
LONG_VIDEO_HEIGHT = 1080
LONG_MAX_DURATION = 300.0  # YouTube Long max duration (5 minutes)
LONG_DEFAULT_DURATION_PER_IMAGE = 3.0  # Default per image for long videos

# File Paths
OUTPUT_DIR = BASE_DIR / "static" / "videos"
TEMP_DIR = BASE_DIR / "temp"
LOGS_DIR = BASE_DIR / "logs"
IMAGES_DIR = BASE_DIR / "static" / "images"
AUDIO_DIR = BASE_DIR / "static" / "audio"

# Create directories if they don't exist
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
TEMP_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)
IMAGES_DIR.mkdir(parents=True, exist_ok=True)
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

# Supported file formats
SUPPORTED_IMAGE_FORMATS = ['jpg', 'jpeg', 'png', 'bmp', 'tiff']
SUPPORTED_AUDIO_FORMATS = ['mp3', 'wav', 'aac', 'm4a']

# Video codec settings
VIDEO_CODEC = 'mp4v'
AUDIO_CODEC = 'aac'

# Logging settings
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

# Security settings
ALLOWED_ORIGINS = ["*"]
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB

# Environment settings
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
DEBUG = ENVIRONMENT == "development"
