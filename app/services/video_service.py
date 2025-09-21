import cv2
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import glob
import requests
from io import BytesIO
from typing import List, Optional, Tuple, Dict
import logging
import math
import random
import time
try:
    from moviepy.editor import *
    MOVIEPY_AVAILABLE = True
except ImportError:
    MOVIEPY_AVAILABLE = False
import tempfile
from app.core.config import *
from app.utils.file_utils import cleanup_temp_files, ensure_directory_exists
from app.utils.validators import validate_image_paths
from app.services.voice_service import VoiceService

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class VideoService:
    def __init__(self):
        self.supported_formats = SUPPORTED_IMAGE_FORMATS
        self.temp_dir = TEMP_DIR
        self.output_dir = OUTPUT_DIR
        self.voice_service = VoiceService()
        ensure_directory_exists(self.temp_dir)
        ensure_directory_exists(self.output_dir)
    
    def download_image_from_url(self, url: str) -> str:
        """
        Download image from URL and save to temporary file
        """
        try:
            # Handle Google Drive URLs
            if 'drive.google.com' in url:
                url = self._convert_google_drive_url(url)
                logger.info(f"Converted Google Drive URL to direct download: {url}")
            
            # Set headers to mimic a browser request
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
            
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            
            # Validate that we got image content
            content_type = response.headers.get('content-type', '').lower()
            if not any(img_type in content_type for img_type in ['image/', 'application/octet-stream']):
                logger.warning(f"Unexpected content type: {content_type}")
            
            # Create temporary filename with proper extension
            temp_filename = f"temp_{hash(url)}.jpg"
            temp_path = self.temp_dir / temp_filename
            
            # Save image
            with open(temp_path, 'wb') as f:
                f.write(response.content)
            
            # Validate the downloaded image
            if not self._validate_image_file(str(temp_path)):
                raise ValueError(f"Downloaded file is not a valid image: {temp_path}")
            
            logger.info(f"Successfully downloaded and validated image: {temp_path}")
            return str(temp_path)
            
        except Exception as e:
            logger.error(f"Error downloading image from {url}: {str(e)}")
            raise
    
    def _convert_google_drive_url(self, url: str) -> str:
        """
        Convert Google Drive sharing URL to direct download URL
        """
        if 'drive.google.com/file/d/' in url:
            # Extract file ID from URL
            file_id = url.split('/file/d/')[1].split('/')[0]
            return f"https://drive.google.com/uc?export=download&id={file_id}"
        return url
    
    def _validate_image_file(self, file_path: str) -> bool:
        """
        Validate that the downloaded file is a valid image
        """
        try:
            # Try to read with OpenCV
            img = cv2.imread(file_path)
            if img is not None:
                return True
            
            # Try to read with PIL as backup
            from PIL import Image
            with Image.open(file_path) as img:
                img.verify()
                return True
                
        except Exception as e:
            logger.warning(f"Image validation failed for {file_path}: {str(e)}")
            return False
    
    def process_image_paths(self, image_paths: List[str]) -> List[str]:
        """
        Process image paths - download from URLs or use local paths
        """
        logger.info(f"Processing {len(image_paths)} image paths...")
        
        # Validate image paths first
        valid_paths = validate_image_paths(image_paths)
        logger.info(f"Validated {len(valid_paths)} image paths")
        
        processed_paths = []
        
        for i, path in enumerate(valid_paths):
            logger.info(f"Processing image {i+1}/{len(valid_paths)}: {path}")
            
            if path.startswith(('http://', 'https://')):
                # Download from URL
                try:
                    local_path = self.download_image_from_url(path)
                    processed_paths.append(local_path)
                    logger.info(f"Successfully downloaded: {path} -> {local_path}")
                except Exception as e:
                    logger.error(f"Failed to download {path}: {str(e)}")
            else:
                # Use local path
                if os.path.exists(path):
                    processed_paths.append(path)
                    logger.info(f"Using local image: {path}")
                else:
                    logger.warning(f"Image not found: {path}")
        
        logger.info(f"Successfully processed {len(processed_paths)} images")
        return processed_paths
    
    def create_video_from_images_and_transcript(
        self, 
        image_paths: List[str], 
        transcript: str, 
        output_video: str, 
        fps: int = 30, 
        duration_per_image: float = 2.0,
        video_type: str = "slideshow"
    ):
        """
        Create video from images and transcript
        """
        try:
            # Process image paths
            processed_paths = self.process_image_paths(image_paths)
            
            if not processed_paths:
                raise ValueError("No valid images found")
            
            if video_type == "slideshow":
                self.create_slideshow_video(processed_paths, output_video, duration_per_image, fps)
            elif video_type == "sequence":
                self.images_to_video_opencv(processed_paths, output_video, fps, duration_per_image)
            else:
                raise ValueError(f"Unsupported video type: {video_type}")
            
            logger.info(f"Video created successfully: {output_video}")
            
        except Exception as e:
            logger.error(f"Error creating video: {str(e)}")
            raise
        finally:
            # Clean up temporary files
            self.cleanup_temp_files()
    
    def images_to_video_opencv(self, image_paths: List[str], output_video: str, fps: int = 30, duration_per_image: float = 2.0):
        """
        Create video from images using OpenCV
        """
        if not image_paths:
            raise ValueError("No images provided")
        
        # Read first image to get dimensions
        first_image = cv2.imread(image_paths[0])
        if first_image is None:
            raise ValueError(f"Could not read first image: {image_paths[0]}")
        
        height, width, layers = first_image.shape
        
        # Define codec and create VideoWriter
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        video_writer = cv2.VideoWriter(output_video, fourcc, fps, (width, height))
        
        frames_per_image = int(fps * duration_per_image)
        logger.info(f"Creating video with {len(image_paths)} images, {frames_per_image} frames per image...")
        
        for i, image_path in enumerate(image_paths):
            img = cv2.imread(image_path)
            if img is not None:
                # Resize image if needed to match first image dimensions
                img = cv2.resize(img, (width, height))
                
                # Write frames for this image
                for _ in range(frames_per_image):
                    video_writer.write(img)
            
            if (i + 1) % 10 == 0:
                logger.info(f"Processed {i + 1}/{len(image_paths)} images")
        
        video_writer.release()
        cv2.destroyAllWindows()
        logger.info(f"Video saved as: {output_video}")
    
    def create_static_video(self, image_path: str, output_video: str, duration: float = 5, fps: int = 30):
        """
        Create a video from a single static image
        """
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Could not load image: {image_path}")
        
        height, width, layers = img.shape
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        video_writer = cv2.VideoWriter(output_video, fourcc, fps, (width, height))
        
        total_frames = int(duration * fps)
        logger.info(f"Creating {duration}s video from single image...")
        
        for frame in range(total_frames):
            video_writer.write(img)
            if (frame + 1) % (fps * 1) == 0:  # Print every second
                logger.info(f"Progress: {(frame + 1) // fps}/{duration} seconds")
        
        video_writer.release()
        cv2.destroyAllWindows()
        logger.info(f"Video saved as: {output_video}")
    
    def create_slideshow_video(self, image_paths: List[str], output_video: str, slide_duration: float = 2, fps: int = 30):
        """
        Create a slideshow video with fade transitions
        """
        if not image_paths:
            raise ValueError("No images provided")
        
        logger.info(f"🎬 Starting slideshow video creation...")
        logger.info(f"📊 Parameters: slide_duration={slide_duration}, fps={fps}")
        
        # Read and resize all images
        processed_images = []
        target_width, target_height = DEFAULT_VIDEO_WIDTH, DEFAULT_VIDEO_HEIGHT
        
        logger.info(f"🖼️  Loading and processing {len(image_paths)} images...")
        
        for i, img_path in enumerate(image_paths):
            logger.info(f"📁 Processing image {i + 1}/{len(image_paths)}: {os.path.basename(img_path)}")
            img = cv2.imread(img_path)
            if img is not None:
                # Resize image while maintaining aspect ratio
                img = self.resize_with_padding(img, target_width, target_height)
                processed_images.append(img)
                logger.info(f"✅ Image {i + 1} processed successfully")
            else:
                logger.warning(f"⚠️  Could not read image: {img_path}")
        
        if not processed_images:
            raise ValueError("No valid images found")
        
        # Create video writer
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        video_writer = cv2.VideoWriter(output_video, fourcc, fps, (target_width, target_height))
        
        # Check if video writer is opened successfully
        if not video_writer.isOpened():
            logger.error("❌ Failed to open video writer")
            raise RuntimeError("Could not initialize video writer")
        
        frames_per_slide = int(slide_duration * fps)
        transition_frames = fps // 2  # 0.5 second transition
        total_frames = len(processed_images) * frames_per_slide + (len(processed_images) - 1) * transition_frames
        
        logger.info(f"🎯 Video specs: {target_width}x{target_height}, {total_frames} total frames")
        logger.info(f"📈 Creating slideshow with {len(processed_images)} images...")
        
        current_frame = 0
        
        for i, img in enumerate(processed_images):
            logger.info(f"🎞️  Processing slide {i + 1}/{len(processed_images)}")
            
            # Add frames for current image
            for frame in range(frames_per_slide):
                video_writer.write(img)
                current_frame += 1
                
                # Progress logging every 25% of slide frames
                if frame % max(1, frames_per_slide // 4) == 0:
                    slide_progress = (frame / frames_per_slide) * 100
                    overall_progress = (current_frame / total_frames) * 100
                    logger.info(f"📈 Slide {i + 1} progress: {slide_progress:.1f}% | Overall: {overall_progress:.1f}%")
            
            # Add transition to next image (except for last image)
            if i < len(processed_images) - 1:
                logger.info(f"🔄 Creating transition to next slide...")
                next_img = processed_images[i + 1]
                for frame in range(transition_frames):
                    alpha = frame / transition_frames
                    blended = cv2.addWeighted(img, 1 - alpha, next_img, alpha, 0)
                    video_writer.write(blended)
                    current_frame += 1
                
                logger.info(f"✅ Transition completed")
            
            logger.info(f"✅ Completed slide {i + 1}/{len(processed_images)}")
        
        # Ensure video writer is properly released
        video_writer.release()
        cv2.destroyAllWindows()
        
        # Verify the video file was written correctly
        if not os.path.exists(output_video):
            raise RuntimeError(f"Video file was not created: {output_video}")
        
        # Check if file is not empty
        if os.path.getsize(output_video) == 0:
            raise RuntimeError(f"Video file is empty: {output_video}")
        
        # Get file size
        file_size = os.path.getsize(output_video) / (1024 * 1024)  # MB
        total_duration = len(processed_images) * slide_duration + (len(processed_images) - 1) * 0.5
        
        logger.info(f"🎉 Slideshow video creation completed!")
        logger.info(f"💾 Video saved: {output_video}")
        logger.info(f"📏 File size: {file_size:.2f} MB")
        logger.info(f"⏱️  Total duration: {total_duration:.1f} seconds")
    
    def resize_with_padding(self, image, target_width, target_height):
        """Resize image while maintaining aspect ratio with padding"""
        h, w = image.shape[:2]
        aspect_ratio = w / h
        target_aspect_ratio = target_width / target_height
        
        if aspect_ratio > target_aspect_ratio:
            # Image is wider
            new_width = target_width
            new_height = int(target_width / aspect_ratio)
        else:
            # Image is taller
            new_height = target_height
            new_width = int(target_height * aspect_ratio)
        
        # Resize image
        resized = cv2.resize(image, (new_width, new_height))
        
        # Create padded image
        padded = np.zeros((target_height, target_width, 3), dtype=np.uint8)
        y_offset = (target_height - new_height) // 2
        x_offset = (target_width - new_width) // 2
        padded[y_offset:y_offset + new_height, x_offset:x_offset + new_width] = resized
        
        return padded
    
    def create_ken_burns_video(self, image_paths: List[str], output_video: str, duration_per_image: float = 3.0, fps: int = 30):
        """
        Create Ken Burns effect video with zoom and pan animations
        """
        if not image_paths:
            raise ValueError("No images provided")
        
        processed_paths = self.process_image_paths(image_paths)
        if not processed_paths:
            raise ValueError("No valid images found")
        
        # Create video writer
        target_width, target_height = DEFAULT_VIDEO_WIDTH, DEFAULT_VIDEO_HEIGHT
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        video_writer = cv2.VideoWriter(output_video, fourcc, fps, (target_width, target_height))
        
        frames_per_image = int(duration_per_image * fps)
        
        logger.info(f"Creating Ken Burns effect video with {len(processed_paths)} images...")
        
        for i, img_path in enumerate(processed_paths):
            img = cv2.imread(img_path)
            if img is None:
                continue
            
            # Resize image to be larger than target to allow for zoom/pan
            h, w = img.shape[:2]
            scale_factor = 1.3  # Make image 30% larger
            new_w, new_h = int(w * scale_factor), int(h * scale_factor)
            img_resized = cv2.resize(img, (new_w, new_h))
            
            # Generate random start and end positions for pan
            start_x = random.randint(0, new_w - target_width)
            start_y = random.randint(0, new_h - target_height)
            end_x = random.randint(0, new_w - target_width)
            end_y = random.randint(0, new_h - target_height)
            
            for frame in range(frames_per_image):
                # Calculate current position with smooth interpolation
                progress = frame / frames_per_image
                current_x = int(start_x + (end_x - start_x) * progress)
                current_y = int(start_y + (end_y - start_y) * progress)
                
                # Crop the image at current position
                cropped = img_resized[current_y:current_y + target_height, 
                                    current_x:current_x + target_width]
                
                # Ensure the cropped image is the right size
                if cropped.shape[:2] != (target_height, target_width):
                    cropped = cv2.resize(cropped, (target_width, target_height))
                
                video_writer.write(cropped)
            
            logger.info(f"Processed Ken Burns frame {i + 1}/{len(processed_paths)}")
        
        video_writer.release()
        cv2.destroyAllWindows()
        logger.info(f"Ken Burns video saved as: {output_video}")
    
    def create_zoom_video(self, image_paths: List[str], output_video: str, zoom_type: str = "zoom_in", 
                         duration_per_image: float = 3.0, fps: int = 30):
        """
        Create zoom effect video (zoom in, zoom out, or zoom in-out)
        """
        if not image_paths:
            raise ValueError("No images provided")
        
        logger.info(f"🎬 Starting zoom video creation...")
        logger.info(f"📊 Parameters: zoom_type={zoom_type}, fps={fps}, duration_per_image={duration_per_image}")
        
        processed_paths = self.process_image_paths(image_paths)
        if not processed_paths:
            raise ValueError("No valid images found")
        
        target_width, target_height = DEFAULT_VIDEO_WIDTH, DEFAULT_VIDEO_HEIGHT
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        video_writer = cv2.VideoWriter(output_video, fourcc, fps, (target_width, target_height))
        
        frames_per_image = int(duration_per_image * fps)
        total_frames = len(processed_paths) * frames_per_image
        
        logger.info(f"🎯 Video specs: {target_width}x{target_height}, {total_frames} total frames")
        logger.info(f"📁 Processing {len(processed_paths)} images...")
        
        current_frame = 0
        
        for i, img_path in enumerate(processed_paths):
            logger.info(f"🖼️  Processing image {i + 1}/{len(processed_paths)}: {os.path.basename(img_path)}")
            
            img = cv2.imread(img_path)
            if img is None:
                logger.error(f"❌ Could not read image: {img_path}")
                logger.error(f"📁 File exists: {os.path.exists(img_path)}")
                if os.path.exists(img_path):
                    file_size = os.path.getsize(img_path)
                    logger.error(f"📏 File size: {file_size} bytes")
                raise ValueError(f"Failed to read image: {img_path}. Please check if the file is a valid image format.")
            
            # Resize image to be larger than target
            h, w = img.shape[:2]
            scale_factor = 1.5
            new_w, new_h = int(w * scale_factor), int(h * scale_factor)
            img_resized = cv2.resize(img, (new_w, new_h))
            
            # Center the image
            center_x, center_y = new_w // 2, new_h // 2
            half_w, half_h = target_width // 2, target_height // 2
            
            logger.info(f"🔍 Creating {frames_per_image} frames for zoom effect...")
            
            for frame in range(frames_per_image):
                progress = frame / frames_per_image
                current_frame += 1
                
                if zoom_type == "zoom_in":
                    # Start large, end normal
                    current_scale = 1.5 - (0.5 * progress)
                elif zoom_type == "zoom_out":
                    # Start normal, end large
                    current_scale = 1.0 + (0.5 * progress)
                elif zoom_type == "zoom_in_out":
                    # Start large, zoom in, then zoom out
                    if progress < 0.5:
                        current_scale = 1.5 - (progress * 2 * 0.5)
                    else:
                        current_scale = 1.0 + ((progress - 0.5) * 2 * 0.5)
                
                # Calculate current crop size
                current_w = int(target_width * current_scale)
                current_h = int(target_height * current_scale)
                
                # Ensure we don't exceed image bounds
                current_w = min(current_w, new_w)
                current_h = min(current_h, new_h)
                
                # Calculate crop position (centered)
                x1 = max(0, center_x - current_w // 2)
                y1 = max(0, center_y - current_h // 2)
                x2 = min(new_w, x1 + current_w)
                y2 = min(new_h, y1 + current_h)
                
                # Crop and resize
                cropped = img_resized[y1:y2, x1:x2]
                final_frame = cv2.resize(cropped, (target_width, target_height))
                
                video_writer.write(final_frame)
                
                # Progress logging every 10% of frames
                if frame % max(1, frames_per_image // 10) == 0:
                    frame_progress = (frame / frames_per_image) * 100
                    overall_progress = (current_frame / total_frames) * 100
                    logger.info(f"📈 Image {i + 1} progress: {frame_progress:.1f}% | Overall: {overall_progress:.1f}%")
            
            logger.info(f"✅ Completed image {i + 1}/{len(processed_paths)}")
        
        video_writer.release()
        cv2.destroyAllWindows()
        
        # Get file size
        file_size = os.path.getsize(output_video) / (1024 * 1024)  # MB
        logger.info(f"🎉 Zoom video creation completed!")
        logger.info(f"💾 Video saved: {output_video}")
        logger.info(f"📏 File size: {file_size:.2f} MB")
        logger.info(f"⏱️  Total duration: {len(processed_paths) * duration_per_image:.1f} seconds")
    
    def create_text_overlay_video(self, image_paths: List[str], output_video: str, 
                                 text_overlays: List[Dict], duration_per_image: float = 3.0, fps: int = 30):
        """
        Create video with text overlays on images
        text_overlays format: [{"text": "Hello", "position": (100, 100), "color": (255, 255, 255), "size": 50}]
        """
        if not image_paths:
            raise ValueError("No images provided")
        
        processed_paths = self.process_image_paths(image_paths)
        if not processed_paths:
            raise ValueError("No valid images found")
        
        target_width, target_height = DEFAULT_VIDEO_WIDTH, DEFAULT_VIDEO_HEIGHT
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        video_writer = cv2.VideoWriter(output_video, fourcc, fps, (target_width, target_height))
        
        frames_per_image = int(duration_per_image * fps)
        
        logger.info(f"Creating text overlay video with {len(processed_paths)} images...")
        
        for i, img_path in enumerate(processed_paths):
            img = cv2.imread(img_path)
            if img is None:
                continue
            
            # Resize image to target dimensions
            img = self.resize_with_padding(img, target_width, target_height)
            
            # Get text overlay for this image (cycle through if fewer overlays than images)
            overlay = text_overlays[i % len(text_overlays)] if text_overlays else None
            
            for frame in range(frames_per_image):
                frame_img = img.copy()
                
                if overlay:
                    # Add text overlay
                    text = overlay.get("text", "")
                    position = overlay.get("position", (100, 100))
                    color = overlay.get("color", (255, 255, 255))
                    font_scale = overlay.get("size", 50) / 50.0  # Convert to OpenCV scale
                    thickness = overlay.get("thickness", 2)
                    
                    # Add text with background
                    font = cv2.FONT_HERSHEY_SIMPLEX
                    text_size = cv2.getTextSize(text, font, font_scale, thickness)[0]
                    
                    # Add background rectangle
                    padding = 10
                    cv2.rectangle(frame_img, 
                                (position[0] - padding, position[1] - text_size[1] - padding),
                                (position[0] + text_size[0] + padding, position[1] + padding),
                                (0, 0, 0), -1)
                    
                    # Add text
                    cv2.putText(frame_img, text, position, font, font_scale, color, thickness)
                
                video_writer.write(frame_img)
            
            logger.info(f"Processed text overlay frame {i + 1}/{len(processed_paths)}")
        
        video_writer.release()
        cv2.destroyAllWindows()
        logger.info(f"Text overlay video saved as: {output_video}")
    
    def create_motion_video(self, image_paths: List[str], output_video: str, 
                           motion_type: str = "slide_left", duration_per_image: float = 3.0, fps: int = 30):
        """
        Create video with motion effects (slide, bounce, rotate)
        """
        if not image_paths:
            raise ValueError("No images provided")
        
        processed_paths = self.process_image_paths(image_paths)
        if not processed_paths:
            raise ValueError("No valid images found")
        
        target_width, target_height = DEFAULT_VIDEO_WIDTH, DEFAULT_VIDEO_HEIGHT
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        video_writer = cv2.VideoWriter(output_video, fourcc, fps, (target_width, target_height))
        
        frames_per_image = int(duration_per_image * fps)
        
        logger.info(f"Creating motion video with {len(processed_paths)} images...")
        
        for i, img_path in enumerate(processed_paths):
            img = cv2.imread(img_path)
            if img is None:
                continue
            
            # Resize image to target dimensions
            img = self.resize_with_padding(img, target_width, target_height)
            
            for frame in range(frames_per_image):
                progress = frame / frames_per_image
                frame_img = np.zeros((target_height, target_width, 3), dtype=np.uint8)
                
                if motion_type == "slide_left":
                    # Slide from right to left
                    x_offset = int((1 - progress) * target_width)
                    frame_img[:, x_offset:x_offset + target_width] = img[:, :target_width - x_offset]
                
                elif motion_type == "slide_right":
                    # Slide from left to right
                    x_offset = int(progress * target_width)
                    frame_img[:, x_offset:x_offset + target_width] = img[:, :target_width - x_offset]
                
                elif motion_type == "slide_up":
                    # Slide from bottom to top
                    y_offset = int((1 - progress) * target_height)
                    frame_img[y_offset:y_offset + target_height, :] = img[:target_height - y_offset, :]
                
                elif motion_type == "slide_down":
                    # Slide from top to bottom
                    y_offset = int(progress * target_height)
                    frame_img[y_offset:y_offset + target_height, :] = img[:target_height - y_offset, :]
                
                elif motion_type == "bounce":
                    # Bounce effect
                    bounce_height = int(50 * abs(math.sin(progress * math.pi * 4)))
                    y_offset = target_height - bounce_height - 100
                    frame_img[y_offset:y_offset + target_height, :] = img[:target_height, :]
                
                elif motion_type == "rotate":
                    # Rotation effect
                    angle = progress * 360
                    center = (target_width // 2, target_height // 2)
                    rotation_matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
                    frame_img = cv2.warpAffine(img, rotation_matrix, (target_width, target_height))
                
                video_writer.write(frame_img)
            
            logger.info(f"Processed motion frame {i + 1}/{len(processed_paths)}")
        
        video_writer.release()
        cv2.destroyAllWindows()
        logger.info(f"Motion video saved as: {output_video}")
    
    def create_audio_video(self, image_paths: List[str], output_video: str, audio_path: str = None,
                          duration_per_image: float = 3.0, fps: int = 30):
        """
        Create video with background audio using moviepy
        """
        if not MOVIEPY_AVAILABLE:
            logger.warning("moviepy not available, creating video without audio")
            processed_paths = self.process_image_paths(image_paths)
            if not processed_paths:
                raise ValueError("No valid images found")
            self.create_slideshow_video(processed_paths, output_video, duration_per_image, fps)
            return
            
        try:
            if not image_paths:
                raise ValueError("No images provided")
            
            processed_paths = self.process_image_paths(image_paths)
            if not processed_paths:
                raise ValueError("No valid images found")
            
            # Create video without audio first
            temp_video = output_video.replace('.mp4', '_temp.mp4')
            self.create_slideshow_video(processed_paths, temp_video, duration_per_image, fps)
            
            if audio_path and os.path.exists(audio_path):
                # Add audio to video
                video_clip = VideoFileClip(temp_video)
                audio_clip = AudioFileClip(audio_path)
                
                # Match audio duration to video duration
                if audio_clip.duration > video_clip.duration:
                    audio_clip = audio_clip.subclip(0, video_clip.duration)
                elif audio_clip.duration < video_clip.duration:
                    # Loop audio if it's shorter than video
                    loops_needed = int(video_clip.duration / audio_clip.duration) + 1
                    audio_clip = concatenate_audioclips([audio_clip] * loops_needed)
                    audio_clip = audio_clip.subclip(0, video_clip.duration)
                
                # Combine video and audio
                final_clip = video_clip.set_audio(audio_clip)
                final_clip.write_videofile(output_video, codec='libx264', audio_codec='aac')
                
                # Clean up
                video_clip.close()
                audio_clip.close()
                final_clip.close()
                os.remove(temp_video)
                
                logger.info(f"Audio video saved as: {output_video}")
            else:
                # No audio, just rename temp file
                os.rename(temp_video, output_video)
                logger.info(f"Video without audio saved as: {output_video}")
                
        except Exception as e:
            logger.error(f"Error creating audio video: {str(e)}")
            raise
    
    def create_advanced_transitions_video(self, image_paths: List[str], output_video: str,
                                        transition_type: str = "wipe", duration_per_image: float = 3.0, fps: int = 30):
        """
        Create video with advanced transition effects
        """
        if not image_paths:
            raise ValueError("No images provided")
        
        processed_paths = self.process_image_paths(image_paths)
        if not processed_paths:
            raise ValueError("No valid images found")
        
        target_width, target_height = DEFAULT_VIDEO_WIDTH, DEFAULT_VIDEO_HEIGHT
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        video_writer = cv2.VideoWriter(output_video, fourcc, fps, (target_width, target_height))
        
        frames_per_image = int(duration_per_image * fps)
        transition_frames = fps // 2  # 0.5 second transition
        
        logger.info(f"Creating advanced transitions video with {len(processed_paths)} images...")
        
        for i, img_path in enumerate(processed_paths):
            img = cv2.imread(img_path)
            if img is None:
                continue
            
            img = self.resize_with_padding(img, target_width, target_height)
            
            # Add frames for current image
            for frame in range(frames_per_image):
                video_writer.write(img)
            
            # Add transition to next image (except for last image)
            if i < len(processed_paths) - 1:
                next_img = cv2.imread(processed_paths[i + 1])
                if next_img is not None:
                    next_img = self.resize_with_padding(next_img, target_width, target_height)
                    
                    for frame in range(transition_frames):
                        progress = frame / transition_frames
                        
                        if transition_type == "wipe":
                            # Wipe transition
                            wipe_position = int(progress * target_width)
                            transition_frame = img.copy()
                            transition_frame[:, wipe_position:] = next_img[:, wipe_position:]
                        
                        elif transition_type == "circle":
                            # Circular wipe
                            center = (target_width // 2, target_height // 2)
                            max_radius = int(math.sqrt(target_width**2 + target_height**2) / 2)
                            current_radius = int(progress * max_radius)
                            
                            transition_frame = img.copy()
                            mask = np.zeros((target_height, target_width), dtype=np.uint8)
                            cv2.circle(mask, center, current_radius, 255, -1)
                            transition_frame[mask == 255] = next_img[mask == 255]
                        
                        elif transition_type == "spiral":
                            # Spiral transition
                            transition_frame = img.copy()
                            for y in range(target_height):
                                for x in range(target_width):
                                    # Calculate spiral distance
                                    center_x, center_y = target_width // 2, target_height // 2
                                    dx, dy = x - center_x, y - center_y
                                    angle = math.atan2(dy, dx)
                                    distance = math.sqrt(dx*dx + dy*dy)
                                    spiral_angle = distance * 0.1 + angle * 2
                                    
                                    if (spiral_angle + progress * 4 * math.pi) % (2 * math.pi) < math.pi:
                                        transition_frame[y, x] = next_img[y, x]
                        
                        video_writer.write(transition_frame)
            
            logger.info(f"Processed advanced transition frame {i + 1}/{len(processed_paths)}")
        
        video_writer.release()
        cv2.destroyAllWindows()
        logger.info(f"Advanced transitions video saved as: {output_video}")
    
    def cleanup_temp_files(self):
        """
        Clean up temporary downloaded files
        """
        cleanup_temp_files(self.temp_dir)
    
    def create_youtube_shorts_video(self, image_paths: List[str], output_video: str, 
                                   video_type: str = "zoom_in", duration_per_image: float = 3.0, 
                                   fps: int = 30, max_duration: float = 60.0):
        """
        Create YouTube Shorts format video (9:16 aspect ratio, vertical)
        """
        if not image_paths:
            raise ValueError("No images provided")
        
        logger.info(f"📱 Starting YouTube Shorts video creation...")
        logger.info(f"📊 Parameters: video_type={video_type}, fps={fps}, duration_per_image={duration_per_image}")
        logger.info(f"📐 Format: {SHORTS_VIDEO_WIDTH}x{SHORTS_VIDEO_HEIGHT} (9:16 aspect ratio)")
        
        # Calculate total duration and adjust if needed
        total_duration = len(image_paths) * duration_per_image
        if total_duration > max_duration:
            duration_per_image = max_duration / len(image_paths)
            logger.info(f"⏱️  Adjusted duration per image to {duration_per_image:.1f}s to fit {max_duration}s limit")
        
        processed_paths = self.process_image_paths(image_paths)
        if not processed_paths:
            raise ValueError("No valid images found")
        
        # Use YouTube Shorts dimensions
        target_width, target_height = SHORTS_VIDEO_WIDTH, SHORTS_VIDEO_HEIGHT
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        video_writer = cv2.VideoWriter(output_video, fourcc, fps, (target_width, target_height))
        
        frames_per_image = int(duration_per_image * fps)
        total_frames = len(processed_paths) * frames_per_image
        
        logger.info(f"🎯 Video specs: {target_width}x{target_height}, {total_frames} total frames")
        logger.info(f"📁 Processing {len(processed_paths)} images for vertical format...")
        
        current_frame = 0
        
        for i, img_path in enumerate(processed_paths):
            logger.info(f"🖼️  Processing image {i + 1}/{len(processed_paths)}: {os.path.basename(img_path)}")
            
            img = cv2.imread(img_path)
            if img is None:
                logger.error(f"❌ Could not read image: {img_path}")
                raise ValueError(f"Failed to read image: {img_path}")
            
            # Resize image for vertical format with proper aspect ratio
            img_resized = self.resize_for_vertical_video(img, target_width, target_height)
            
            if video_type == "zoom_in":
                # Create zoom in effect for vertical video
                self._create_vertical_zoom_effect(video_writer, img_resized, frames_per_image, "zoom_in", current_frame, total_frames, i + 1, len(processed_paths))
            elif video_type == "slideshow":
                # Create slideshow for vertical video
                self._create_vertical_slideshow(video_writer, img_resized, frames_per_image, current_frame, total_frames, i + 1, len(processed_paths))
            elif video_type == "ken_burns":
                # Create Ken Burns effect for vertical video
                self._create_vertical_ken_burns(video_writer, img_resized, frames_per_image, current_frame, total_frames, i + 1, len(processed_paths))
            else:
                # Default to static display
                self._create_vertical_static(video_writer, img_resized, frames_per_image, current_frame, total_frames, i + 1, len(processed_paths))
            
            current_frame += frames_per_image
            logger.info(f"✅ Completed image {i + 1}/{len(processed_paths)}")
        
        video_writer.release()
        cv2.destroyAllWindows()
        
        # Get file size
        file_size = os.path.getsize(output_video) / (1024 * 1024)  # MB
        final_duration = len(processed_paths) * duration_per_image
        
        logger.info(f"🎉 YouTube Shorts video creation completed!")
        logger.info(f"💾 Video saved: {output_video}")
        logger.info(f"📏 File size: {file_size:.2f} MB")
        logger.info(f"⏱️  Total duration: {final_duration:.1f} seconds")
        logger.info(f"📱 Format: {target_width}x{target_height} (YouTube Shorts ready!)")
    
    def create_youtube_long_video(self, image_paths: List[str], output_video: str, 
                                 video_type: str = "zoom_in", duration_per_image: float = 3.0, 
                                 fps: int = 30, max_duration: float = 300.0):
        """
        Create YouTube Long format video (16:9 aspect ratio, horizontal)
        """
        if not image_paths:
            raise ValueError("No images provided")
        
        logger.info(f"📺 Starting YouTube Long video creation...")
        logger.info(f"📊 Parameters: video_type={video_type}, fps={fps}, duration_per_image={duration_per_image}")
        logger.info(f"📐 Format: {LONG_VIDEO_WIDTH}x{LONG_VIDEO_HEIGHT} (16:9 aspect ratio)")
        
        # Calculate total duration and adjust if needed
        total_duration = len(image_paths) * duration_per_image
        if total_duration > max_duration:
            duration_per_image = max_duration / len(image_paths)
            logger.info(f"⏱️  Adjusted duration per image to {duration_per_image:.1f}s to fit {max_duration}s limit")
        
        processed_paths = self.process_image_paths(image_paths)
        if not processed_paths:
            raise ValueError("No valid images found")
        
        # Use YouTube Long dimensions
        target_width, target_height = LONG_VIDEO_WIDTH, LONG_VIDEO_HEIGHT
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        video_writer = cv2.VideoWriter(output_video, fourcc, fps, (target_width, target_height))
        
        frames_per_image = int(duration_per_image * fps)
        total_frames = len(processed_paths) * frames_per_image
        
        logger.info(f"🎯 Video specs: {target_width}x{target_height}, {total_frames} total frames")
        logger.info(f"📁 Processing {len(processed_paths)} images for horizontal format...")
        
        current_frame = 0
        
        for i, img_path in enumerate(processed_paths):
            logger.info(f"🖼️  Processing image {i + 1}/{len(processed_paths)}: {os.path.basename(img_path)}")
            
            img = cv2.imread(img_path)
            if img is None:
                logger.error(f"❌ Could not read image: {img_path}")
                raise ValueError(f"Failed to read image: {img_path}")
            
            # Resize image for horizontal format with proper aspect ratio
            img_resized = self.resize_for_horizontal_video(img, target_width, target_height)
            
            if video_type == "zoom_in":
                # Create zoom in effect for horizontal video
                self._create_horizontal_zoom_effect(video_writer, img_resized, frames_per_image, "zoom_in", current_frame, total_frames, i + 1, len(processed_paths))
            elif video_type == "slideshow":
                # Create slideshow for horizontal video
                self._create_horizontal_slideshow(video_writer, img_resized, frames_per_image, current_frame, total_frames, i + 1, len(processed_paths))
            elif video_type == "ken_burns":
                # Create Ken Burns effect for horizontal video
                self._create_horizontal_ken_burns(video_writer, img_resized, frames_per_image, current_frame, total_frames, i + 1, len(processed_paths))
            else:
                # Default to static display
                self._create_horizontal_static(video_writer, img_resized, frames_per_image, current_frame, total_frames, i + 1, len(processed_paths))
            
            current_frame += frames_per_image
            logger.info(f"✅ Completed image {i + 1}/{len(processed_paths)}")
        
        video_writer.release()
        cv2.destroyAllWindows()
        
        # Get file size
        file_size = os.path.getsize(output_video) / (1024 * 1024)  # MB
        final_duration = len(processed_paths) * duration_per_image
        
        logger.info(f"🎉 YouTube Long video creation completed!")
        logger.info(f"💾 Video saved: {output_video}")
        logger.info(f"📏 File size: {file_size:.2f} MB")
        logger.info(f"⏱️  Total duration: {final_duration:.1f} seconds")
        logger.info(f"📺 Format: {target_width}x{target_height} (YouTube Long ready!)")
    
    def resize_for_horizontal_video(self, image, target_width: int, target_height: int):
        """
        Resize image for horizontal video format (16:9 aspect ratio)
        """
        h, w = image.shape[:2]
        
        # Calculate scale to fit width (since we want horizontal format)
        scale = target_width / w
        new_w = target_width
        new_h = int(h * scale)
        
        # Resize image
        resized = cv2.resize(image, (new_w, new_h))
        
        # If height is less than target, pad with black bars
        if new_h < target_height:
            pad_height = target_height - new_h
            top_pad = pad_height // 2
            bottom_pad = pad_height - top_pad
            
            # Create black padding
            padded = cv2.copyMakeBorder(
                resized, top_pad, bottom_pad, 0, 0, 
                cv2.BORDER_CONSTANT, value=[0, 0, 0]
            )
            return padded
        
        # If height is more than target, crop from center
        elif new_h > target_height:
            start_y = (new_h - target_height) // 2
            cropped = resized[start_y:start_y + target_height, :]
            return cropped
        
        return resized
    
    def resize_for_vertical_video(self, image, target_width: int, target_height: int):
        """
        Resize image for vertical video format (9:16 aspect ratio)
        """
        h, w = image.shape[:2]
        
        # Calculate scale to fit height (since we want vertical format)
        scale = target_height / h
        new_w = int(w * scale)
        new_h = target_height
        
        # Resize image
        resized = cv2.resize(image, (new_w, new_h))
        
        # If width is less than target, pad with black bars
        if new_w < target_width:
            pad_width = target_width - new_w
            left_pad = pad_width // 2
            right_pad = pad_width - left_pad
            
            # Create black padding
            padded = cv2.copyMakeBorder(
                resized, 0, 0, left_pad, right_pad, 
                cv2.BORDER_CONSTANT, value=[0, 0, 0]
            )
            return padded
        
        # If width is more than target, crop from center
        elif new_w > target_width:
            start_x = (new_w - target_width) // 2
            cropped = resized[:, start_x:start_x + target_width]
            return cropped
        
        return resized
    
    def _create_vertical_zoom_effect(self, video_writer, img, frames_per_image, zoom_type, current_frame, total_frames, img_num, total_images):
        """Create zoom effect for vertical video"""
        h, w = img.shape[:2]
        scale_factor = 1.3  # Start with larger scale for vertical
        new_w, new_h = int(w * scale_factor), int(h * scale_factor)
        img_resized = cv2.resize(img, (new_w, new_h))
        
        center_x, center_y = new_w // 2, new_h // 2
        target_width, target_height = SHORTS_VIDEO_WIDTH, SHORTS_VIDEO_HEIGHT
        
        logger.info(f"🔍 Creating {frames_per_image} frames for vertical zoom effect...")
        
        for frame in range(frames_per_image):
            progress = frame / frames_per_image
            
            if zoom_type == "zoom_in":
                current_scale = scale_factor - (0.3 * progress)
            else:
                current_scale = 1.0 + (0.3 * progress)
            
            current_w = int(target_width * current_scale)
            current_h = int(target_height * current_scale)
            
            current_w = min(current_w, new_w)
            current_h = min(current_h, new_h)
            
            x1 = max(0, center_x - current_w // 2)
            y1 = max(0, center_y - current_h // 2)
            x2 = min(new_w, x1 + current_w)
            y2 = min(new_h, y1 + current_h)
            
            cropped = img_resized[y1:y2, x1:x2]
            final_frame = cv2.resize(cropped, (target_width, target_height))
            
            video_writer.write(final_frame)
            
            if frame % max(1, frames_per_image // 10) == 0:
                frame_progress = (frame / frames_per_image) * 100
                overall_progress = ((current_frame + frame) / total_frames) * 100
                logger.info(f"📈 Image {img_num} progress: {frame_progress:.1f}% | Overall: {overall_progress:.1f}%")
    
    def _create_vertical_slideshow(self, video_writer, img, frames_per_image, current_frame, total_frames, img_num, total_images):
        """Create slideshow for vertical video"""
        logger.info(f"🎞️  Creating {frames_per_image} frames for vertical slideshow...")
        
        for frame in range(frames_per_image):
            video_writer.write(img)
            
            if frame % max(1, frames_per_image // 4) == 0:
                frame_progress = (frame / frames_per_image) * 100
                overall_progress = ((current_frame + frame) / total_frames) * 100
                logger.info(f"📈 Image {img_num} progress: {frame_progress:.1f}% | Overall: {overall_progress:.1f}%")
    
    def _create_vertical_ken_burns(self, video_writer, img, frames_per_image, current_frame, total_frames, img_num, total_images):
        """Create Ken Burns effect for vertical video"""
        h, w = img.shape[:2]
        scale_factor = 1.2
        new_w, new_h = int(w * scale_factor), int(h * scale_factor)
        img_resized = cv2.resize(img, (new_w, new_h))
        
        target_width, target_height = SHORTS_VIDEO_WIDTH, SHORTS_VIDEO_HEIGHT
        
        # Define start and end positions for vertical Ken Burns
        start_x = (new_w - target_width) // 4
        start_y = (new_h - target_height) // 4
        end_x = (new_w - target_width) * 3 // 4
        end_y = (new_h - target_height) * 3 // 4
        
        logger.info(f"🎬 Creating {frames_per_image} frames for vertical Ken Burns effect...")
        
        for frame in range(frames_per_image):
            progress = frame / frames_per_image
            
            # Interpolate position
            current_x = int(start_x + (end_x - start_x) * progress)
            current_y = int(start_y + (end_y - start_y) * progress)
            
            # Ensure bounds
            current_x = max(0, min(current_x, new_w - target_width))
            current_y = max(0, min(current_y, new_h - target_height))
            
            # Crop and resize
            cropped = img_resized[current_y:current_y + target_height, current_x:current_x + target_width]
            final_frame = cv2.resize(cropped, (target_width, target_height))
            
            video_writer.write(final_frame)
            
            if frame % max(1, frames_per_image // 10) == 0:
                frame_progress = (frame / frames_per_image) * 100
                overall_progress = ((current_frame + frame) / total_frames) * 100
                logger.info(f"📈 Image {img_num} progress: {frame_progress:.1f}% | Overall: {overall_progress:.1f}%")
    
    def _create_vertical_static(self, video_writer, img, frames_per_image, current_frame, total_frames, img_num, total_images):
        """Create static display for vertical video"""
        logger.info(f"📷 Creating {frames_per_image} frames for static display...")
        
        for frame in range(frames_per_image):
            video_writer.write(img)
            
            if frame % max(1, frames_per_image // 4) == 0:
                frame_progress = (frame / frames_per_image) * 100
                overall_progress = ((current_frame + frame) / total_frames) * 100
                logger.info(f"📈 Image {img_num} progress: {frame_progress:.1f}% | Overall: {overall_progress:.1f}%")
    
    def _create_horizontal_zoom_effect(self, video_writer, img, frames_per_image, zoom_type, current_frame, total_frames, img_num, total_images):
        """Create zoom effect for horizontal video"""
        h, w = img.shape[:2]
        scale_factor = 1.3  # Start with larger scale for horizontal
        new_w, new_h = int(w * scale_factor), int(h * scale_factor)
        img_resized = cv2.resize(img, (new_w, new_h))
        
        center_x, center_y = new_w // 2, new_h // 2
        target_width, target_height = LONG_VIDEO_WIDTH, LONG_VIDEO_HEIGHT
        
        logger.info(f"🔍 Creating {frames_per_image} frames for horizontal zoom effect...")
        
        for frame in range(frames_per_image):
            progress = frame / frames_per_image
            
            if zoom_type == "zoom_in":
                current_scale = scale_factor - (0.3 * progress)
            else:
                current_scale = 1.0 + (0.3 * progress)
            
            current_w = int(target_width * current_scale)
            current_h = int(target_height * current_scale)
            
            current_w = min(current_w, new_w)
            current_h = min(current_h, new_h)
            
            x1 = max(0, center_x - current_w // 2)
            y1 = max(0, center_y - current_h // 2)
            x2 = min(new_w, x1 + current_w)
            y2 = min(new_h, y1 + current_h)
            
            cropped = img_resized[y1:y2, x1:x2]
            final_frame = cv2.resize(cropped, (target_width, target_height))
            
            video_writer.write(final_frame)
            
            if frame % max(1, frames_per_image // 10) == 0:
                frame_progress = (frame / frames_per_image) * 100
                overall_progress = ((current_frame + frame) / total_frames) * 100
                logger.info(f"📈 Image {img_num} progress: {frame_progress:.1f}% | Overall: {overall_progress:.1f}%")
    
    def _create_horizontal_slideshow(self, video_writer, img, frames_per_image, current_frame, total_frames, img_num, total_images):
        """Create slideshow for horizontal video"""
        logger.info(f"🎞️  Creating {frames_per_image} frames for horizontal slideshow...")
        
        for frame in range(frames_per_image):
            video_writer.write(img)
            
            if frame % max(1, frames_per_image // 4) == 0:
                frame_progress = (frame / frames_per_image) * 100
                overall_progress = ((current_frame + frame) / total_frames) * 100
                logger.info(f"📈 Image {img_num} progress: {frame_progress:.1f}% | Overall: {overall_progress:.1f}%")
    
    def _create_horizontal_ken_burns(self, video_writer, img, frames_per_image, current_frame, total_frames, img_num, total_images):
        """Create Ken Burns effect for horizontal video"""
        h, w = img.shape[:2]
        scale_factor = 1.2
        new_w, new_h = int(w * scale_factor), int(h * scale_factor)
        img_resized = cv2.resize(img, (new_w, new_h))
        
        target_width, target_height = LONG_VIDEO_WIDTH, LONG_VIDEO_HEIGHT
        
        # Random start and end positions for panning
        start_x = random.randint(0, max(1, new_w - target_width))
        start_y = random.randint(0, max(1, new_h - target_height))
        end_x = random.randint(0, max(1, new_w - target_width))
        end_y = random.randint(0, max(1, new_h - target_height))
        
        logger.info(f"🎬 Creating {frames_per_image} frames for horizontal Ken Burns effect...")
        
        for frame in range(frames_per_image):
            progress = frame / frames_per_image
            
            # Interpolate position
            current_x = int(start_x + (end_x - start_x) * progress)
            current_y = int(start_y + (end_y - start_y) * progress)
            
            # Ensure bounds
            current_x = max(0, min(current_x, new_w - target_width))
            current_y = max(0, min(current_y, new_h - target_height))
            
            cropped = img_resized[current_y:current_y + target_height, current_x:current_x + target_width]
            video_writer.write(cropped)
            
            if frame % max(1, frames_per_image // 4) == 0:
                frame_progress = (frame / frames_per_image) * 100
                overall_progress = ((current_frame + frame) / total_frames) * 100
                logger.info(f"📈 Image {img_num} progress: {frame_progress:.1f}% | Overall: {overall_progress:.1f}%")
    
    def _create_horizontal_static(self, video_writer, img, frames_per_image, current_frame, total_frames, img_num, total_images):
        """Create static display for horizontal video"""
        logger.info(f"📷 Creating {frames_per_image} frames for horizontal static display...")
        
        for frame in range(frames_per_image):
            video_writer.write(img)
            
            if frame % max(1, frames_per_image // 4) == 0:
                frame_progress = (frame / frames_per_image) * 100
                overall_progress = ((current_frame + frame) / total_frames) * 100
                logger.info(f"📈 Image {img_num} progress: {frame_progress:.1f}% | Overall: {overall_progress:.1f}%")
    
    def create_voice_video(self, image_paths: List[str], transcript: str, output_video: str,
                          video_type: str = "slideshow", duration_per_image: float = 3.0,
                          fps: int = 30, voice_type: str = "gtts", language: str = "en",
                          slow_speech: bool = False, target_width: int = None, target_height: int = None):
        """
        Create video with voice narration from transcript
        """
        if not image_paths:
            raise ValueError("No images provided")
        
        if not transcript.strip():
            raise ValueError("Transcript cannot be empty")
        
        # Use default dimensions if not specified
        if target_width is None:
            target_width = DEFAULT_VIDEO_WIDTH
        if target_height is None:
            target_height = DEFAULT_VIDEO_HEIGHT
        
        logger.info(f"🎤 Starting voice video creation...")
        logger.info(f"📊 Parameters: video_type={video_type}, fps={fps}, duration_per_image={duration_per_image}")
        logger.info(f"🗣️  Voice: {voice_type}, Language: {language}, Slow: {slow_speech}")
        logger.info(f"📝 Transcript length: {len(transcript)} characters")
        
        # Generate voice audio
        audio_filename = f"voice_{hash(transcript)}.mp3"
        audio_path = str(self.temp_dir / audio_filename)
        
        logger.info(f"🎵 Generating voice audio...")
        self.voice_service.text_to_speech(
            transcript, audio_path, voice_type, language, slow_speech
        )
        
        # Get audio duration
        audio_duration = self.voice_service.get_audio_duration(audio_path)
        logger.info(f"⏱️  Audio duration: {audio_duration:.1f} seconds")
        
        # Always use audio duration as the primary duration (prioritize audio over duration_per_image)
        logger.info(f"🎯 Using audio duration as primary duration: {audio_duration:.1f} seconds")
        
        # Adjust video duration to match audio
        total_video_duration = len(image_paths) * duration_per_image
        if abs(total_video_duration - audio_duration) > 1.0:  # If difference > 1 second
            duration_per_image = audio_duration / len(image_paths)
            logger.info(f"⏱️  Adjusted duration per image to {duration_per_image:.1f}s to match audio")
        
        # Final duration will always be audio duration
        final_duration = audio_duration
        logger.info(f"🎯 Final video duration will be: {final_duration:.1f} seconds (matching audio)")
        
        # Create video without audio first
        temp_video_path = str(self.temp_dir / f"temp_video_{hash(transcript)}.mp4")
        
        if video_type == "slideshow":
            self.create_slideshow_video(image_paths, temp_video_path, duration_per_image, fps)
        elif video_type == "zoom_in":
            self.create_zoom_video(image_paths, temp_video_path, "zoom_in", duration_per_image, fps)
        elif video_type == "ken_burns":
            self.create_ken_burns_video(image_paths, temp_video_path, duration_per_image, fps)
        else:
            self.create_video_from_images_and_transcript(
                image_paths, transcript, temp_video_path, fps, duration_per_image, video_type
            )
        
        # Combine video with audio
        logger.info(f"🎵 Combining video with voice audio...")
        self._combine_video_audio(temp_video_path, audio_path, output_video, expected_audio_duration=audio_duration)
        
        # Cleanup temporary files
        try:
            os.remove(temp_video_path)
            os.remove(audio_path)
            logger.info("🧹 Cleaned up temporary files")
        except Exception as e:
            logger.warning(f"⚠️  Error cleaning up temp files: {str(e)}")
        
        # Get file size
        file_size = os.path.getsize(output_video) / (1024 * 1024)  # MB
        
        logger.info(f"🎉 Voice video creation completed!")
        logger.info(f"💾 Video saved: {output_video}")
        logger.info(f"📏 File size: {file_size:.2f} MB")
        logger.info(f"⏱️  Total duration: {audio_duration:.1f} seconds")
        logger.info(f"🎤 Voice: {voice_type} ({language})")
    
    def create_voice_youtube_shorts(self, image_paths: List[str], transcript: str, output_video: str,
                                   video_type: str = "zoom_in", duration_per_image: float = 3.0,
                                   fps: int = 30, voice_type: str = "gtts", language: str = "en",
                                   slow_speech: bool = False, max_duration: float = 60.0):
        """
        Create YouTube Shorts with voice narration
        """
        if not image_paths:
            raise ValueError("No images provided")
        
        if not transcript.strip():
            raise ValueError("Transcript cannot be empty")
        
        logger.info(f"📱 Starting voice YouTube Shorts creation...")
        logger.info(f"📊 Parameters: video_type={video_type}, fps={fps}, duration_per_image={duration_per_image}")
        logger.info(f"🗣️  Voice: {voice_type}, Language: {language}, Slow: {slow_speech}")
        logger.info(f"📐 Format: {SHORTS_VIDEO_WIDTH}x{SHORTS_VIDEO_HEIGHT} (9:16 aspect ratio)")
        logger.info(f"📝 Transcript length: {len(transcript)} characters")
        
        # Generate voice audio
        audio_filename = f"voice_shorts_{hash(transcript)}.mp3"
        audio_path = str(self.temp_dir / audio_filename)
        
        logger.info(f"🎵 Generating voice audio...")
        self.voice_service.text_to_speech(
            transcript, audio_path, voice_type, language, slow_speech
        )
        
        # Get audio duration
        audio_duration = self.voice_service.get_audio_duration(audio_path)
        logger.info(f"⏱️  Audio duration: {audio_duration:.1f} seconds")
        
        # Use audio duration as the maximum duration (prioritize audio over max_duration parameter)
        effective_max_duration = min(audio_duration, max_duration)
        logger.info(f"🎯 Using effective max duration: {effective_max_duration:.1f} seconds (audio: {audio_duration:.1f}s, limit: {max_duration}s)")
        
        # Only truncate if audio exceeds the platform limit (60s for YouTube Shorts)
        if audio_duration > max_duration:
            logger.warning(f"⚠️  Audio duration ({audio_duration:.1f}s) exceeds YouTube Shorts limit ({max_duration}s)")
            logger.info(f"📝 Truncating transcript to fit platform limit")
            
            # Truncate transcript intelligently (at sentence boundaries)
            truncated_ratio = max_duration / audio_duration
            target_length = int(len(transcript) * truncated_ratio)
            
            # Find the last complete sentence within the target length
            truncated_text = transcript[:target_length]
            last_period = truncated_text.rfind('.')
            last_exclamation = truncated_text.rfind('!')
            last_question = truncated_text.rfind('?')
            
            # Use the last sentence ending found
            last_sentence_end = max(last_period, last_exclamation, last_question)
            if last_sentence_end > target_length * 0.7:  # If we can keep at least 70% of target
                truncated_text = transcript[:last_sentence_end + 1]
            else:
                # Fall back to word boundary
                last_space = truncated_text.rfind(' ')
                if last_space > target_length * 0.8:
                    truncated_text = transcript[:last_space]
            
            logger.info(f"📝 Original: {len(transcript)} chars, Truncated: {len(truncated_text)} chars")
            
            # Regenerate audio with truncated text
            self.voice_service.text_to_speech(
                truncated_text, audio_path, voice_type, language, slow_speech
            )
            audio_duration = self.voice_service.get_audio_duration(audio_path)
            logger.info(f"⏱️  New audio duration: {audio_duration:.1f} seconds")
        
        # Always use audio duration as the final duration
        final_duration = audio_duration
        logger.info(f"🎯 Final video duration will be: {final_duration:.1f} seconds (matching audio)")
        
        # Adjust video duration to match audio
        total_video_duration = len(image_paths) * duration_per_image
        if abs(total_video_duration - audio_duration) > 1.0:  # If difference > 1 second
            duration_per_image = audio_duration / len(image_paths)
            logger.info(f"⏱️  Adjusted duration per image to {duration_per_image:.1f}s to match audio")
        
        # Create YouTube Shorts video without audio first
        temp_video_path = str(self.temp_dir / f"temp_shorts_{hash(transcript)}.mp4")
        
        self.create_youtube_shorts_video(
            image_paths, temp_video_path, video_type, duration_per_image, fps, max_duration
        )
        
        # Combine video with audio
        logger.info(f"🎵 Combining YouTube Shorts with voice audio...")
        self._combine_video_audio(temp_video_path, audio_path, output_video, expected_audio_duration=audio_duration)
        
        # Cleanup temporary files
        try:
            os.remove(temp_video_path)
            os.remove(audio_path)
            logger.info("🧹 Cleaned up temporary files")
        except Exception as e:
            logger.warning(f"⚠️  Error cleaning up temp files: {str(e)}")
        
        # Get file size
        file_size = os.path.getsize(output_video) / (1024 * 1024)  # MB
        
        logger.info(f"🎉 Voice YouTube Shorts creation completed!")
        logger.info(f"💾 Video saved: {output_video}")
        logger.info(f"📏 File size: {file_size:.2f} MB")
        logger.info(f"⏱️  Total duration: {audio_duration:.1f} seconds")
        logger.info(f"📱 Format: {SHORTS_VIDEO_WIDTH}x{SHORTS_VIDEO_HEIGHT} (YouTube Shorts ready!)")
        logger.info(f"🎤 Voice: {voice_type} ({language})")
    
    def create_voice_youtube_long(self, image_paths: List[str], transcript: str, output_video: str,
                                 video_type: str = "zoom_in", duration_per_image: float = 3.0,
                                 fps: int = 30, voice_type: str = "gtts", language: str = "en",
                                 slow_speech: bool = False, max_duration: float = 300.0):
        """
        Create YouTube Long format video with voice narration
        """
        if not image_paths:
            raise ValueError("No images provided")
        
        if not transcript.strip():
            raise ValueError("Transcript cannot be empty")
        
        logger.info(f"📺 Starting voice YouTube Long creation...")
        logger.info(f"📊 Parameters: video_type={video_type}, fps={fps}, duration_per_image={duration_per_image}")
        logger.info(f"🗣️  Voice: {voice_type}, Language: {language}, Slow: {slow_speech}")
        logger.info(f"📐 Format: {LONG_VIDEO_WIDTH}x{LONG_VIDEO_HEIGHT} (16:9 aspect ratio)")
        logger.info(f"📝 Transcript length: {len(transcript)} characters")
        
        # Generate voice audio
        audio_filename = f"voice_long_{hash(transcript)}.mp3"
        audio_path = str(self.temp_dir / audio_filename)
        
        logger.info(f"🎵 Generating voice audio...")
        self.voice_service.text_to_speech(
            transcript, audio_path, voice_type, language, slow_speech
        )
        
        # Get audio duration
        audio_duration = self.voice_service.get_audio_duration(audio_path)
        logger.info(f"⏱️  Audio duration: {audio_duration:.1f} seconds")
        
        # Use audio duration as the maximum duration (prioritize audio over max_duration parameter)
        effective_max_duration = min(audio_duration, max_duration)
        logger.info(f"🎯 Using effective max duration: {effective_max_duration:.1f} seconds (audio: {audio_duration:.1f}s, limit: {max_duration}s)")
        
        # Only truncate if audio exceeds the platform limit (300s for YouTube Long)
        if audio_duration > max_duration:
            logger.warning(f"⚠️  Audio duration ({audio_duration:.1f}s) exceeds YouTube Long limit ({max_duration}s)")
            logger.info(f"📝 Truncating transcript to fit platform limit")
            
            # Truncate transcript intelligently (at sentence boundaries)
            truncated_ratio = max_duration / audio_duration
            target_length = int(len(transcript) * truncated_ratio)
            
            # Find the last complete sentence within the target length
            truncated_text = transcript[:target_length]
            last_period = truncated_text.rfind('.')
            last_exclamation = truncated_text.rfind('!')
            last_question = truncated_text.rfind('?')
            
            # Use the last sentence ending found
            last_sentence_end = max(last_period, last_exclamation, last_question)
            if last_sentence_end > target_length * 0.7:  # If we can keep at least 70% of target
                truncated_text = transcript[:last_sentence_end + 1]
            else:
                # Fall back to word boundary
                last_space = truncated_text.rfind(' ')
                if last_space > target_length * 0.8:
                    truncated_text = transcript[:last_space]
            
            logger.info(f"📝 Original: {len(transcript)} chars, Truncated: {len(truncated_text)} chars")
            
            # Regenerate audio with truncated text
            self.voice_service.text_to_speech(
                truncated_text, audio_path, voice_type, language, slow_speech
            )
            audio_duration = self.voice_service.get_audio_duration(audio_path)
            logger.info(f"⏱️  New audio duration: {audio_duration:.1f} seconds")
        
        # Always use audio duration as the final duration
        final_duration = audio_duration
        logger.info(f"🎯 Final video duration will be: {final_duration:.1f} seconds (matching audio)")
        
        # Adjust video duration to match audio
        total_video_duration = len(image_paths) * duration_per_image
        if abs(total_video_duration - audio_duration) > 1.0:  # If difference > 1 second
            duration_per_image = audio_duration / len(image_paths)
            logger.info(f"⏱️  Adjusted duration per image to {duration_per_image:.1f}s to match audio")
        
        # Create YouTube Long video without audio first
        temp_video_path = str(self.temp_dir / f"temp_long_{hash(transcript)}.mp4")
        
        self.create_youtube_long_video(
            image_paths, temp_video_path, video_type, duration_per_image, fps, max_duration
        )
        
        # Combine video with audio
        logger.info(f"🎵 Combining YouTube Long with voice audio...")
        self._combine_video_audio(temp_video_path, audio_path, output_video, expected_audio_duration=audio_duration)
        
        # Cleanup temporary files
        try:
            os.remove(temp_video_path)
            os.remove(audio_path)
            logger.info("🧹 Cleaned up temporary files")
        except Exception as e:
            logger.warning(f"⚠️  Error cleaning up temp files: {str(e)}")
        
        # Get file size
        file_size = os.path.getsize(output_video) / (1024 * 1024)  # MB
        
        logger.info(f"🎉 Voice YouTube Long creation completed!")
        logger.info(f"💾 Video saved: {output_video}")
        logger.info(f"📏 File size: {file_size:.2f} MB")
        logger.info(f"⏱️  Total duration: {audio_duration:.1f} seconds")
        logger.info(f"📺 Format: {LONG_VIDEO_WIDTH}x{LONG_VIDEO_HEIGHT} (YouTube Long ready!)")
        logger.info(f"🎤 Voice: {voice_type} ({language})")
    
    def _combine_video_audio(self, video_path: str, audio_path: str, output_path: str, expected_audio_duration: float = None):
        """
        Combine video with audio using moviepy
        """
        if not MOVIEPY_AVAILABLE:
            logger.warning("⚠️  moviepy not available, video will be created without audio")
            # Just copy the video file
            import shutil
            shutil.copy2(video_path, output_path)
            return
        
        try:
            logger.info(f"🎬 Combining video with audio using moviepy...")
            
            # Load video and audio
            video = VideoFileClip(video_path)
            audio = AudioFileClip(audio_path)
            
            logger.info(f"📊 Video duration: {video.duration:.2f}s, Audio duration: {audio.duration:.2f}s")
            
            # Use MoviePy's audio duration as the authoritative source since that's what we'll use
            # The voice service duration might be calculated differently (pydub vs moviepy)
            target_duration = audio.duration
            if expected_audio_duration is not None:
                logger.info(f"🎯 Voice service calculated: {expected_audio_duration:.2f}s, MoviePy reports: {audio.duration:.2f}s")
                logger.info(f"🎯 Using MoviePy duration as authoritative: {target_duration:.2f}s")
            
            # For voice videos, we want the video to match the expected audio duration exactly
            # But we need to be careful about bounds checking
            if video.duration > target_duration:
                # Trim video to match expected audio duration
                video = video.subclip(0, target_duration)
                logger.info(f"✂️  Trimmed video to match expected audio duration ({target_duration:.2f}s)")
            elif target_duration > video.duration:
                # Only trim audio if it's actually longer than the video
                # and ensure we don't exceed the actual audio duration
                actual_audio_duration = min(audio.duration, target_duration)
                if actual_audio_duration > video.duration:
                    audio = audio.subclip(0, video.duration)
                    logger.info(f"✂️  Trimmed audio to match video duration ({video.duration:.2f}s)")
                else:
                    logger.info(f"ℹ️  Audio duration ({actual_audio_duration:.2f}s) is shorter than video ({video.duration:.2f}s), keeping as is")
            
            # Set audio to video
            final_video = video.set_audio(audio)
            
            # Write final video
            final_video.write_videofile(
                output_path,
                codec='libx264',
                audio_codec='aac',
                temp_audiofile='temp-audio.m4a',
                remove_temp=True
            )
            
            # Close clips
            video.close()
            audio.close()
            final_video.close()
            
            logger.info(f"✅ Video and audio combined successfully")
            
        except Exception as e:
            logger.error(f"❌ Error combining video with audio: {str(e)}")
            # Fallback: just copy the video file
            import shutil
            import os
            try:
                if os.path.exists(video_path):
                    shutil.copy2(video_path, output_path)
                    logger.warning("⚠️  Fallback: Video created without audio")
                else:
                    logger.error(f"❌ Video file not found: {video_path}")
                    # Create an empty file to indicate failure
                    with open(output_path, 'w') as f:
                        f.write("")
            except Exception as fallback_error:
                logger.error(f"❌ Fallback also failed: {str(fallback_error)}")
                # Create an empty file to indicate failure
                with open(output_path, 'w') as f:
                    f.write("")
    
    def combine_videos(self, video_sequence: Dict[str, str], output_path: str, transition_duration: float = 0.5, fps: int = 30):
        """
        Combine multiple videos into one video in sequence order
        
        Args:
            video_sequence: Dictionary with sequence order as key and video ID as value
            output_path: Path for the combined video output
            transition_duration: Duration of transition between videos
            fps: Frames per second for output video
        """
        if not MOVIEPY_AVAILABLE:
            raise RuntimeError("MoviePy is required for video combination")
        
        logger.info(f"🎬 Starting video combination...")
        logger.info(f"📊 Combining {len(video_sequence)} videos")
        logger.info(f"⏱️  Transition duration: {transition_duration}s")
        logger.info(f"🎞️  Output FPS: {fps}")
        
        try:
            from moviepy.editor import VideoFileClip, concatenate_videoclips, CompositeVideoClip
            
            # Sort video sequence by order (convert keys to int for proper sorting)
            sorted_sequence = sorted(video_sequence.items(), key=lambda x: int(x[0]))
            logger.info(f"📋 Video sequence order: {[f'{order}: {video_id}' for order, video_id in sorted_sequence]}")
            
            # Load all video clips in sequence order
            video_clips = []
            total_duration = 0
            
            for i, (order, video_id) in enumerate(sorted_sequence):
                logger.info(f"📁 Loading video {i + 1}/{len(sorted_sequence)} (order {order}): {video_id}")
                
                # Find the video file
                video_path = self._find_video_file(video_id)
                if not video_path:
                    raise FileNotFoundError(f"Video file not found for ID: {video_id}")
                
                # Wait for video file to be completely written (prevents race conditions)
                logger.info(f"⏳ Waiting for video file to be ready: {video_id}")
                if not self._wait_for_video_file_ready(video_path):
                    raise RuntimeError(f"Video file not ready for reading: {video_id}")
                
                # Load video clip
                clip = VideoFileClip(video_path)
                video_clips.append(clip)
                total_duration += clip.duration
                
                logger.info(f"✅ Loaded video {i + 1} (order {order}): {clip.duration:.2f}s")
            
            logger.info(f"📊 Total duration: {total_duration:.2f}s")
            
            # Combine videos with transitions
            if len(video_clips) == 1:
                # Single video, no transitions needed
                final_video = video_clips[0]
            else:
                # Multiple videos, add transitions
                logger.info(f"🔄 Adding transitions between videos...")
                
                # Create transition clips
                transition_clips = []
                for i in range(len(video_clips) - 1):
                    # Create a fade transition between videos
                    current_clip = video_clips[i]
                    next_clip = video_clips[i + 1]
                    
                    # Fade out current clip
                    fade_out = current_clip.fadeout(transition_duration)
                    # Fade in next clip
                    fade_in = next_clip.fadein(transition_duration)
                    
                    # Add to transition clips
                    transition_clips.append(fade_out)
                    transition_clips.append(fade_in)
                
                # Add the last clip without fade out
                transition_clips.append(video_clips[-1])
                
                # Concatenate all clips
                final_video = concatenate_videoclips(transition_clips, method="compose")
            
            # Write the final video
            logger.info(f"💾 Writing combined video to: {output_path}")
            final_video.write_videofile(
                output_path,
                codec='libx264',
                audio_codec='aac',
                fps=fps,
                verbose=False,
                logger=None
            )
            
            # Close all clips
            for clip in video_clips:
                clip.close()
            final_video.close()
            
            # Get file size
            file_size = os.path.getsize(output_path) / (1024 * 1024)  # MB
            
            logger.info(f"✅ Video combination completed!")
            logger.info(f"💾 Combined video saved: {output_path}")
            logger.info(f"📏 File size: {file_size:.2f} MB")
            logger.info(f"⏱️  Total duration: {total_duration:.2f} seconds")
            
        except Exception as e:
            logger.error(f"❌ Error combining videos: {str(e)}")
            raise
    
    def _find_video_file(self, video_id: str) -> str:
        """
        Find the video file for a given video ID
        
        Args:
            video_id: The video ID to find
            
        Returns:
            Path to the video file or None if not found
        """
        # Possible video file patterns
        possible_names = [
            f"{video_id}.mp4",
            f"{video_id}_voice.mp4",
            f"{video_id}_voice_shorts.mp4",
            f"{video_id}_voice_long.mp4",
            f"{video_id}_shorts.mp4"
        ]
        
        # Check in output directory
        for name in possible_names:
            video_path = OUTPUT_DIR / name
            if video_path.exists():
                return str(video_path)
        
        return None

    def _wait_for_video_file_ready(self, video_path: str, max_wait_time: int = 30) -> bool:
        """
        Wait for a video file to be completely written and ready for reading
        This prevents race conditions when MoviePy is still writing the file
        """
        start_time = time.time()
        last_size = 0
        stable_count = 0
        
        while time.time() - start_time < max_wait_time:
            try:
                if not os.path.exists(video_path):
                    time.sleep(0.5)
                    continue
                
                current_size = os.path.getsize(video_path)
                
                # If file size is stable for 3 consecutive checks, consider it ready
                if current_size == last_size and current_size > 0:
                    stable_count += 1
                    if stable_count >= 3:
                        # Additional check: try to read the file with MoviePy
                        try:
                            from moviepy.editor import VideoFileClip
                            test_clip = VideoFileClip(video_path)
                            duration = test_clip.duration
                            test_clip.close()
                            if duration > 0:
                                logger.info(f"✅ Video file ready: {video_path} ({current_size} bytes, {duration:.2f}s)")
                                return True
                        except Exception as e:
                            logger.debug(f"Video file not ready yet: {e}")
                            stable_count = 0
                else:
                    stable_count = 0
                
                last_size = current_size
                time.sleep(0.5)
                
            except Exception as e:
                logger.debug(f"Error checking video file: {e}")
                time.sleep(0.5)
        
        logger.warning(f"⚠️  Video file not ready after {max_wait_time}s: {video_path}")
        return False
