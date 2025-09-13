"""
Logging configuration
"""
import logging
import os
from pathlib import Path
from config.settings import LOG_LEVEL, LOG_FORMAT, LOGS_DIR

def setup_logging():
    """Setup logging configuration"""
    
    # Create logs directory if it doesn't exist
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    
    # Configure logging
    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL.upper()),
        format=LOG_FORMAT,
        handlers=[
            logging.FileHandler(LOGS_DIR / "app.log"),
            logging.StreamHandler()
        ]
    )
    
    # Create logger
    logger = logging.getLogger(__name__)
    logger.info("Logging configured successfully")
    
    return logger
