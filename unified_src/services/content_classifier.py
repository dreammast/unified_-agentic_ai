"""
Content Classifier Service - Automatically classifies folder content type.
This is an ADD-ONLY module that doesn't affect existing functionality.
"""
import logging
from typing import Dict, List, Any
from enum import Enum

logger = logging.getLogger(__name__)


class ContentType(Enum):
    """Content type classification."""
    CODE_BASE = "codebase"
    DOCUMENT_BASE = "documents"
    HYBRID = "hybrid"
    UNKNOWN = "unknown"


class ContentClassifier:
    """
    Automatically classifies folder content as codebase, documents, or hybrid.
    Non-invasive - only reads and analyzes, never modifies.
    """
    
    def __init__(self, code_threshold: float = 0.6, document_threshold: float = 0.6):
        """
        Initialize classifier.
        
        Args:
            code_threshold: Minimum ratio of code files to classify as CODE_BASE
            document_threshold: Minimum ratio of document files to classify as DOCUMENT_BASE
        """
        self.code_threshold = code_threshold
        self.document_threshold = document_threshold
    
    def classify(self, file_index: List[Dict[str, Any]], stats: Dict[str, int]) -> Dict[str, Any]:
        """
        Classify folder content based on file index and stats.
        
        Args:
            file_index: List of file information dictionaries
            stats: Statistics from folder scan
            
        Returns:
            Classification result with type and confidence
        """
        total_files = stats.get('total_files', 0)
        
        if total_files == 0:
            return {
                'content_type': ContentType.UNKNOWN,
                'confidence': 0.0,
                'reason': 'No files found',
                'details': {}
            }
        
        code_files = stats.get('code_files', 0)
        document_files = stats.get('document_files', 0)
        
        # Calculate ratios
        code_ratio = code_files / total_files if total_files > 0 else 0
        document_ratio = document_files / total_files if total_files > 0 else 0
        
        # Classify based on ratios
        content_type = self._determine_content_type(code_ratio, document_ratio)
        confidence = self._calculate_confidence(code_ratio, document_ratio, content_type)
        
        # Analyze code structure if it's a codebase
        code_structure = None
        if content_type in [ContentType.CODE_BASE, ContentType.HYBRID]:
            code_structure = self._analyze_code_structure(file_index)
        
        # Detect project type
        project_type = self._detect_project_type(file_index) if content_type == ContentType.CODE_BASE else None
        
        result = {
            'content_type': content_type,
            'confidence': confidence,
            'code_ratio': code_ratio,
            'document_ratio': document_ratio,
            'details': {
                'total_files': total_files,
                'code_files': code_files,
                'document_files': document_files,
                'code_structure': code_structure,
                'project_type': project_type
            }
        }
        
        logger.info(f"Classified as {content_type.value} with {confidence:.2%} confidence")
        return result
    
    def _determine_content_type(self, code_ratio: float, document_ratio: float) -> ContentType:
        """Determine content type based on file ratios."""
        if code_ratio >= self.code_threshold:
            return ContentType.CODE_BASE
        elif document_ratio >= self.document_threshold:
            return ContentType.DOCUMENT_BASE
        elif code_ratio > 0 and document_ratio > 0:
            return ContentType.HYBRID
        else:
            return ContentType.UNKNOWN
    
    def _calculate_confidence(self, code_ratio: float, document_ratio: float, content_type: ContentType) -> float:
        """Calculate confidence score for classification."""
        if content_type == ContentType.CODE_BASE:
            return code_ratio
        elif content_type == ContentType.DOCUMENT_BASE:
            return document_ratio
        elif content_type == ContentType.HYBRID:
            # For hybrid, confidence is based on how balanced it is
            balance = 1.0 - abs(code_ratio - document_ratio)
            return balance * 0.8  # Max 80% confidence for hybrid
        else:
            return 0.0
    
    def _analyze_code_structure(self, file_index: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze code structure and organization."""
        code_files = [f for f in file_index if f['type'] == 'code']
        
        # Count by extension
        extensions = {}
        for file in code_files:
            ext = file['extension']
            extensions[ext] = extensions.get(ext, 0) + 1
        
        # Detect common directories
        directories = set()
        for file in code_files:
            rel_path = file['relative_path']
            if '/' in rel_path or '\\' in rel_path:
                dir_name = rel_path.split('/')[0] if '/' in rel_path else rel_path.split('\\')[0]
                directories.add(dir_name)
        
        # Detect configuration files
        config_files = [
            f['name'] for f in file_index 
            if f['name'] in [
                'package.json', 'requirements.txt', 'setup.py', 'pom.xml',
                'build.gradle', 'Cargo.toml', 'go.mod', 'composer.json',
                '.env', 'config.py', 'settings.py', 'tsconfig.json'
            ]
        ]
        
        return {
            'primary_languages': self._get_primary_languages(extensions),
            'file_extensions': extensions,
            'directory_structure': list(directories),
            'config_files': config_files,
            'has_tests': any('test' in d.lower() for d in directories)
        }
    
    def _get_primary_languages(self, extensions: Dict[str, int]) -> List[str]:
        """Determine primary programming languages."""
        language_map = {
            '.py': 'Python',
            '.js': 'JavaScript',
            '.ts': 'TypeScript',
            '.java': 'Java',
            '.cpp': 'C++',
            '.c': 'C',
            '.cs': 'C#',
            '.go': 'Go',
            '.rs': 'Rust',
            '.rb': 'Ruby',
            '.php': 'PHP',
            '.swift': 'Swift',
            '.kt': 'Kotlin'
        }
        
        # Sort by count
        sorted_exts = sorted(extensions.items(), key=lambda x: x[1], reverse=True)
        
        # Get top 3 languages
        languages = []
        for ext, count in sorted_exts[:3]:
            if ext in language_map:
                languages.append(language_map[ext])
        
        return languages
    
    def _detect_project_type(self, file_index: List[Dict[str, Any]]) -> str:
        """Detect project type based on files present."""
        file_names = {f['name'] for f in file_index}
        
        # Check for common project indicators
        if 'package.json' in file_names:
            if 'next.config.js' in file_names:
                return 'Next.js'
            elif 'angular.json' in file_names:
                return 'Angular'
            elif any('react' in f['name'].lower() for f in file_index):
                return 'React'
            else:
                return 'Node.js'
        
        elif 'requirements.txt' in file_names or 'setup.py' in file_names:
            if 'manage.py' in file_names:
                return 'Django'
            elif 'app.py' in file_names or 'main.py' in file_names:
                return 'Flask/FastAPI'
            else:
                return 'Python'
        
        elif 'pom.xml' in file_names:
            return 'Maven (Java)'
        
        elif 'build.gradle' in file_names:
            return 'Gradle (Java/Kotlin)'
        
        elif 'Cargo.toml' in file_names:
            return 'Rust'
        
        elif 'go.mod' in file_names:
            return 'Go'
        
        elif 'composer.json' in file_names:
            return 'PHP'
        
        else:
            return 'Unknown'


def classify_content(file_index: List[Dict[str, Any]], stats: Dict[str, int]) -> Dict[str, Any]:
    """
    Convenience function to classify folder content.
    
    Args:
        file_index: File index from folder scanner
        stats: Statistics from folder scanner
        
    Returns:
        Classification result
    """
    classifier = ContentClassifier()
    return classifier.classify(file_index, stats)
