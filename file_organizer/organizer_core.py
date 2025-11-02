import os
import shutil
import hashlib
from pathlib import Path
from datetime import datetime
import logging
from typing import Dict, List, Set
import platform

class FileOrganizer:
    """Core file organization logic"""
    
    # File type categories with extensions
    FILE_CATEGORIES = {
        'Images': ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp', '.svg', '.heic'],
        'Documents': ['.pdf', '.doc', '.docx', '.txt', '.rtf', '.odt', '.xls', '.xlsx', '.ppt', '.pptx'],
        'Audio': ['.mp3', '.wav', '.flac', '.aac', '.ogg', '.m4a', '.wma'],
        'Video': ['.mp4', '.avi', '.mov', '.wmv', '.flv', '.webm', '.mkv', '.m4v'],
        'Archives': ['.zip', '.rar', '.7z', '.tar', '.gz', '.bz2'],
        'Code': ['.py', '.java', '.cpp', '.c', '.js', '.html', '.css', '.php', '.rb', '.go'],
        'Executables': ['.exe', '.msi', '.dmg', '.pkg', '.deb', '.rpm', '.appimage'],
        'Design': ['.psd', '.ai', '.sketch', '.fig', '.xd'],
        'Database': ['.db', '.sqlite', '.mdb', '.accdb', '.csv'],
        'Ebooks': ['.epub', '.mobi', '.azw3'],
        'Fonts': ['.ttf', '.otf', '.woff', '.woff2']
    }
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.system = platform.system().lower()
        
    def organize_folder(self, source_path: str, organize_by: str = 'category') -> Dict:
        """
        Organize files in the specified folder
        
        Args:
            source_path: Path to organize
            organize_by: 'category', 'date', 'extension', or 'size'
        
        Returns:
            Dictionary with organization results
        """
        source = Path(source_path)
        if not source.exists():
            raise ValueError(f"Source path does not exist: {source_path}")
            
        results = {
            'total_files': 0,
            'moved_files': 0,
            'created_folders': 0,
            'errors': [],
            'organized_files': []
        }
        
        try:
            if organize_by == 'category':
                results = self._organize_by_category(source, results)
            elif organize_by == 'date':
                results = self._organize_by_date(source, results)
            elif organize_by == 'extension':
                results = self._organize_by_extension(source, results)
            elif organize_by == 'size':
                results = self._organize_by_size(source, results)
            else:
                raise ValueError(f"Unknown organization method: {organize_by}")
                
        except Exception as e:
            self.logger.error(f"Error organizing folder: {str(e)}")
            results['errors'].append(str(e))
            
        return results
    
    def _organize_by_category(self, source: Path, results: Dict) -> Dict:
        """Organize files by their category"""
        for file_path in source.iterdir():
            if file_path.is_file():
                results['total_files'] += 1
                
                # Get file category
                category = self._get_file_category(file_path)
                target_dir = source / category
                
                # Create category directory if it doesn't exist
                if not target_dir.exists():
                    target_dir.mkdir()
                    results['created_folders'] += 1
                
                # Move file
                try:
                    target_path = target_dir / file_path.name
                    # Handle duplicate names
                    target_path = self._handle_duplicate(target_path)
                    
                    shutil.move(str(file_path), str(target_path))
                    results['moved_files'] += 1
                    results['organized_files'].append({
                        'original_path': str(file_path),
                        'new_path': str(target_path),
                        'category': category
                    })
                    
                except Exception as e:
                    results['errors'].append(f"Error moving {file_path.name}: {str(e)}")
                    
        return results
    
    def _organize_by_date(self, source: Path, results: Dict) -> Dict:
        """Organize files by creation/modification date"""
        for file_path in source.iterdir():
            if file_path.is_file():
                results['total_files'] += 1
                
                # Get file modification date
                timestamp = file_path.stat().st_mtime
                date_folder = datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d')
                target_dir = source / date_folder
                
                # Create date directory if it doesn't exist
                if not target_dir.exists():
                    target_dir.mkdir()
                    results['created_folders'] += 1
                
                # Move file
                try:
                    target_path = target_dir / file_path.name
                    target_path = self._handle_duplicate(target_path)
                    
                    shutil.move(str(file_path), str(target_path))
                    results['moved_files'] += 1
                    results['organized_files'].append({
                        'original_path': str(file_path),
                        'new_path': str(target_path),
                        'date': date_folder
                    })
                    
                except Exception as e:
                    results['errors'].append(f"Error moving {file_path.name}: {str(e)}")
                    
        return results
    
    def _organize_by_extension(self, source: Path, results: Dict) -> Dict:
        """Organize files by their extension"""
        for file_path in source.iterdir():
            if file_path.is_file():
                results['total_files'] += 1
                
                extension = file_path.suffix.lower()
                if not extension:
                    extension = 'no_extension'
                else:
                    extension = extension[1:]  # Remove the dot
                
                target_dir = source / f"{extension}_files"
                
                # Create extension directory if it doesn't exist
                if not target_dir.exists():
                    target_dir.mkdir()
                    results['created_folders'] += 1
                
                # Move file
                try:
                    target_path = target_dir / file_path.name
                    target_path = self._handle_duplicate(target_path)
                    
                    shutil.move(str(file_path), str(target_path))
                    results['moved_files'] += 1
                    results['organized_files'].append({
                        'original_path': str(file_path),
                        'new_path': str(target_path),
                        'extension': extension
                    })
                    
                except Exception as e:
                    results['errors'].append(f"Error moving {file_path.name}: {str(e)}")
                    
        return results
    
    def _organize_by_size(self, source: Path, results: Dict) -> Dict:
        """Organize files by size categories"""
        size_categories = {
            'Tiny': (0, 1024),           # 0-1KB
            'Small': (1024, 1048576),    # 1KB-1MB
            'Medium': (1048576, 52428800),  # 1MB-50MB
            'Large': (52428800, 1073741824),  # 50MB-1GB
            'Huge': (1073741824, float('inf'))  # 1GB+
        }
        
        for file_path in source.iterdir():
            if file_path.is_file():
                results['total_files'] += 1
                file_size = file_path.stat().st_size
                
                # Determine size category
                size_category = 'Unknown'
                for category, (min_size, max_size) in size_categories.items():
                    if min_size <= file_size < max_size:
                        size_category = category
                        break
                
                target_dir = source / f"{size_category}_Files"
                
                # Create size directory if it doesn't exist
                if not target_dir.exists():
                    target_dir.mkdir()
                    results['created_folders'] += 1
                
                # Move file
                try:
                    target_path = target_dir / file_path.name
                    target_path = self._handle_duplicate(target_path)
                    
                    shutil.move(str(file_path), str(target_path))
                    results['moved_files'] += 1
                    results['organized_files'].append({
                        'original_path': str(file_path),
                        'new_path': str(target_path),
                        'size_category': size_category,
                        'size_bytes': file_size
                    })
                    
                except Exception as e:
                    results['errors'].append(f"Error moving {file_path.name}: {str(e)}")
                    
        return results
    
    def _get_file_category(self, file_path: Path) -> str:
        """Determine the category of a file based on its extension"""
        extension = file_path.suffix.lower()
        
        for category, extensions in self.FILE_CATEGORIES.items():
            if extension in extensions:
                return category
        
        return 'Other'
    
    def _handle_duplicate(self, target_path: Path) -> Path:
        """Handle duplicate file names by adding a number suffix"""
        if not target_path.exists():
            return target_path
            
        counter = 1
        while True:
            new_name = f"{target_path.stem}_{counter}{target_path.suffix}"
            new_path = target_path.parent / new_name
            if not new_path.exists():
                return new_path
            counter += 1
    
    def get_folder_stats(self, folder_path: str) -> Dict:
        """Get statistics about files in a folder"""
        folder = Path(folder_path)
        if not folder.exists():
            raise ValueError(f"Folder does not exist: {folder_path}")
            
        stats = {
            'total_files': 0,
            'total_size': 0,
            'categories': {},
            'extensions': {},
            'recent_files': []
        }
        
        for file_path in folder.rglob('*'):
            if file_path.is_file():
                stats['total_files'] += 1
                file_size = file_path.stat().st_size
                stats['total_size'] += file_size
                
                # Category statistics
                category = self._get_file_category(file_path)
                stats['categories'][category] = stats['categories'].get(category, 0) + 1
                
                # Extension statistics
                extension = file_path.suffix.lower()
                stats['extensions'][extension] = stats['extensions'].get(extension, 0) + 1
                
                # Recent files
                mod_time = file_path.stat().st_mtime
                stats['recent_files'].append({
                    'name': file_path.name,
                    'path': str(file_path),
                    'size': file_size,
                    'modified': datetime.fromtimestamp(mod_time),
                    'category': category
                })
        
        # Sort recent files by modification time
        stats['recent_files'].sort(key=lambda x: x['modified'], reverse=True)
        stats['recent_files'] = stats['recent_files'][:10]  # Top 10
        
        return stats
    
    def find_duplicates(self, folder_path: str) -> Dict:
        """Find duplicate files in a folder based on MD5 hash"""
        folder = Path(folder_path)
        if not folder.exists():
            raise ValueError(f"Folder does not exist: {folder_path}")
            
        hashes = {}
        duplicates = {}
        
        for file_path in folder.rglob('*'):
            if file_path.is_file():
                try:
                    file_hash = self._calculate_file_hash(file_path)
                    if file_hash in hashes:
                        if file_hash not in duplicates:
                            duplicates[file_hash] = [hashes[file_hash]]
                        duplicates[file_hash].append(str(file_path))
                    else:
                        hashes[file_hash] = str(file_path)
                except Exception as e:
                    self.logger.warning(f"Could not read file {file_path}: {str(e)}")
        
        return duplicates
    
    def _calculate_file_hash(self, file_path: Path, chunk_size: int = 8192) -> str:
        """Calculate MD5 hash of a file"""
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(chunk_size), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()