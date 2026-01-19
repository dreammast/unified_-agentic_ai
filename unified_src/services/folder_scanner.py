"""
Folder Scanner Service - Recursively scans folders and builds file index.
This is an ADD-ONLY module that doesn't affect existing functionality.
"""
import os
import logging
from typing import Dict, List, Any, Optional
from pathlib import Path
import mimetypes

logger = logging.getLogger(__name__)

# Code file extensions
CODE_EXTENSIONS = {
    '.py', '.js', '.ts', '.tsx', '.jsx', '.java', '.cpp', '.c', '.h', '.hpp',
    '.cs', '.go', '.rs', '.rb', '.php', '.swift', '.kt', '.scala',
    '.html', '.css', '.scss', '.sass', '.less',
    '.json', '.yaml', '.yml', '.xml', '.toml', '.ini', '.env',
    '.sql', '.sh', '.bash', '.ps1', '.bat'
}

# Document file extensions
DOCUMENT_EXTENSIONS = {
    '.txt', '.md', '.pdf', '.docx', '.doc', '.rtf', '.odt',
    '.csv', '.xlsx', '.xls', '.pptx', '.ppt'
}

# Image extensions (optional)
IMAGE_EXTENSIONS = {
    '.png', '.jpg', '.jpeg', '.gif', '.bmp', '.svg', '.webp', '.ico'
}


class FolderScanner:
    """
    Non-invasive folder scanner that builds a file index.
    Does NOT modify any files or existing functionality.
    """
    
    def __init__(self, max_file_size_mb: int = 10, max_files: int = 1000):
        """
        Initialize folder scanner.
        
        Args:
            max_file_size_mb: Maximum file size to read (in MB)
            max_files: Maximum number of files to process
        """
        self.max_file_size = max_file_size_mb * 1024 * 1024  # Convert to bytes
        self.max_files = max_files
        self.file_index = []
        self.stats = {
            'total_files': 0,
            'code_files': 0,
            'document_files': 0,
            'other_files': 0,
            'skipped_files': 0,
            'total_size_bytes': 0
        }
    
    def scan_folder(self, folder_path: str, recursive: bool = True) -> Dict[str, Any]:
        """
        Scan a folder and build file index.
        
        Args:
            folder_path: Path to folder to scan
            recursive: Whether to scan subdirectories
            
        Returns:
            Dictionary with file index and statistics
        """
        logger.info(f"Scanning folder: {folder_path}")
        
        if not os.path.exists(folder_path):
            logger.error(f"Folder does not exist: {folder_path}")
            return {"error": "Folder not found", "file_index": [], "stats": self.stats}
        
        if not os.path.isdir(folder_path):
            logger.error(f"Path is not a directory: {folder_path}")
            return {"error": "Not a directory", "file_index": [], "stats": self.stats}
        
        # Reset state
        self.file_index = []
        self.stats = {
            'total_files': 0,
            'code_files': 0,
            'document_files': 0,
            'other_files': 0,
            'skipped_files': 0,
            'total_size_bytes': 0
        }
        
        try:
            # Scan the folder
            if recursive:
                self._scan_recursive(folder_path)
            else:
                self._scan_single_level(folder_path)
            
            logger.info(f"Scan complete. Found {self.stats['total_files']} files")
            
            return {
                "file_index": self.file_index,
                "stats": self.stats,
                "folder_path": folder_path
            }
        
        except Exception as e:
            logger.error(f"Error scanning folder: {str(e)}")
            return {"error": str(e), "file_index": self.file_index, "stats": self.stats}
    
    def _scan_recursive(self, folder_path: str):
        """Recursively scan folder and subdirectories."""
        for root, dirs, files in os.walk(folder_path):
            # Skip common directories that should be ignored
            dirs[:] = [d for d in dirs if not self._should_skip_directory(d)]
            
            for file in files:
                if self.stats['total_files'] >= self.max_files:
                    logger.warning(f"Reached maximum file limit ({self.max_files})")
                    return
                
                file_path = os.path.join(root, file)
                self._process_file(file_path, folder_path)
    
    def _scan_single_level(self, folder_path: str):
        """Scan only the top level of the folder."""
        try:
            for item in os.listdir(folder_path):
                item_path = os.path.join(folder_path, item)
                
                if os.path.isfile(item_path):
                    if self.stats['total_files'] >= self.max_files:
                        logger.warning(f"Reached maximum file limit ({self.max_files})")
                        return
                    
                    self._process_file(item_path, folder_path)
        
        except Exception as e:
            logger.error(f"Error scanning single level: {str(e)}")
    
    def _process_file(self, file_path: str, base_folder: str):
        """Process a single file and add to index."""
        try:
            # Get file stats
            file_stats = os.stat(file_path)
            file_size = file_stats.st_size
            
            # Skip if file is too large
            if file_size > self.max_file_size:
                logger.debug(f"Skipping large file: {file_path} ({file_size} bytes)")
                self.stats['skipped_files'] += 1
                return
            
            # Get file extension
            _, ext = os.path.splitext(file_path)
            ext = ext.lower()
            
            # Classify file type
            file_type = self._classify_file_type(ext)
            
            # Get relative path
            relative_path = os.path.relpath(file_path, base_folder)
            
            # Read file content (if text file)
            content = None
            if file_type in ['code', 'document'] and file_size < self.max_file_size:
                content = self._read_file_content(file_path)
            
            # Add to index
            file_info = {
                'path': file_path,
                'relative_path': relative_path,
                'name': os.path.basename(file_path),
                'extension': ext,
                'type': file_type,
                'size_bytes': file_size,
                'content': content,
                'mime_type': mimetypes.guess_type(file_path)[0]
            }
            
            self.file_index.append(file_info)
            
            # Update stats
            self.stats['total_files'] += 1
            self.stats['total_size_bytes'] += file_size
            
            if file_type == 'code':
                self.stats['code_files'] += 1
            elif file_type == 'document':
                self.stats['document_files'] += 1
            else:
                self.stats['other_files'] += 1
        
        except Exception as e:
            logger.error(f"Error processing file {file_path}: {str(e)}")
            self.stats['skipped_files'] += 1
    
    def _classify_file_type(self, extension: str) -> str:
        """Classify file type based on extension."""
        if extension in CODE_EXTENSIONS:
            return 'code'
        elif extension in DOCUMENT_EXTENSIONS:
            return 'document'
        elif extension in IMAGE_EXTENSIONS:
            return 'image'
        else:
            return 'other'
    
    def _read_file_content(self, file_path: str) -> Optional[str]:
        """Safely read file content."""
        try:
            # Try UTF-8 first
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            try:
                # Try with latin-1 as fallback
                with open(file_path, 'r', encoding='latin-1') as f:
                    return f.read()
            except Exception as e:
                logger.debug(f"Could not read file {file_path}: {str(e)}")
                return None
        except Exception as e:
            logger.debug(f"Error reading file {file_path}: {str(e)}")
            return None
    
    def _should_skip_directory(self, dir_name: str) -> bool:
        """Check if directory should be skipped."""
        skip_dirs = {
            '__pycache__', '.git', '.svn', '.hg', 'node_modules',
            'venv', 'env', '.env', 'dist', 'build', '.next',
            '.cache', 'coverage', '.pytest_cache', '.mypy_cache',
            'target', 'bin', 'obj', '.idea', '.vscode'
        }
        return dir_name in skip_dirs or dir_name.startswith('.')


def scan_folder(folder_path: str, recursive: bool = True) -> Dict[str, Any]:
    """
    Convenience function to scan a folder.
    
    Args:
        folder_path: Path to folder
        recursive: Whether to scan recursively
        
    Returns:
        Scan results with file index and stats
    """
    scanner = FolderScanner()
    return scanner.scan_folder(folder_path, recursive)
