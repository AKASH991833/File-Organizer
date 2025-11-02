import json
import os
from pathlib import Path
from typing import Dict, Any

class Config:
    """Configuration management for File Organizer"""
    
    def __init__(self):
        self.config_dir = Path.home() / '.file_organizer'
        self.config_file = self.config_dir / 'config.json'
        self.settings = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file or create default"""
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r') as f:
                    return json.load(f)
            except Exception:
                return self._create_default_config()
        else:
            return self._create_default_config()
    
    def _create_default_config(self) -> Dict[str, Any]:
        """Create default configuration"""
        default_config = {
            'ui': {
                'theme': 'system',
                'window_width': 900,
                'window_height': 700,
                'recent_folders': []
            },
            'organization': {
                'default_method': 'category',
                'create_backup': True,
                'handle_duplicates': True
            },
            'file_categories': {
                'Images': ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp', '.svg', '.heic'],
                'Documents': ['.pdf', '.doc', '.docx', '.txt', '.rtf', '.odt', '.xls', '.xlsx', '.ppt', '.pptx'],
                'Audio': ['.mp3', '.wav', '.flac', '.aac', '.ogg', '.m4a', '.wma'],
                'Video': ['.mp4', '.avi', '.mov', '.wmv', '.flv', '.webm', '.mkv', '.m4v'],
                'Archives': ['.zip', '.rar', '.7z', '.tar', '.gz', '.bz2']
            }
        }
        
        # Ensure config directory exists
        self.config_dir.mkdir(exist_ok=True)
        
        # Save default config
        self._save_config(default_config)
        
        return default_config
    
    def _save_config(self, config: Dict[str, Any]):
        """Save configuration to file"""
        try:
            with open(self.config_file, 'w') as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            print(f"Error saving config: {e}")
    
    def get(self, key: str, default=None):
        """Get configuration value"""
        keys = key.split('.')
        value = self.settings
        for k in keys:
            value = value.get(k, {})
        return value if value != {} else default
    
    def set(self, key: str, value):
        """Set configuration value"""
        keys = key.split('.')
        config = self.settings
        
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        
        config[keys[-1]] = value
        self._save_config(self.settings)
    
    def add_recent_folder(self, folder_path: str):
        """Add folder to recent folders list"""
        recent_folders = self.get('ui.recent_folders', [])
        
        # Remove if already exists
        if folder_path in recent_folders:
            recent_folders.remove(folder_path)
        
        # Add to beginning
        recent_folders.insert(0, folder_path)
        
        # Keep only last 10
        recent_folders = recent_folders[:10]
        
        self.set('ui.recent_folders', recent_folders)