#!/usr/bin/env python3
"""
Ultimate File Organizer - Cross-Platform File Management Solution
Compatible with Windows, macOS, and Linux
"""

import sys
import os
import logging
from pathlib import Path

# Add the current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from organizer_core import FileOrganizer
from gui import FileOrganizerGUI
from config import Config

def setup_logging():
    """Setup logging configuration"""
    log_dir = Path.home() / '.file_organizer' / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_dir / 'file_organizer.log'),
            logging.StreamHandler(sys.stdout)
        ]
    )

def main():
    """Main application entry point"""
    setup_logging()
    logger = logging.getLogger(__name__)
    
    try:
        logger.info("Starting Ultimate File Organizer")
        
        # Initialize configuration
        config = Config()
        
        # Initialize organizer core
        organizer = FileOrganizer(config)
        
        # Launch GUI
        app = FileOrganizerGUI(organizer, config)
        app.run()
        
    except Exception as e:
        logger.error(f"Application failed to start: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()