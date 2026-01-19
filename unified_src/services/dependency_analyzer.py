"""
Dependency Analyzer - Analyzes project dependencies and detects issues.
This is an enhancement to the Folder & Code Analysis module.
"""
import logging
import re
from typing import Dict, List, Any, Set
from collections import defaultdict

logger = logging.getLogger(__name__)


class DependencyAnalyzer:
    """
    Analyzes project dependencies, detects missing/unused packages,
    and generates dependency files.
    """
    
    def __init__(self):
        """Initialize the dependency analyzer."""
        self.python_imports = set()
        self.js_imports = set()
        self.installed_packages = set()
    
    def analyze_dependencies(self, file_index: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyze dependencies across all files.
        
        Args:
            file_index: List of file information from scanner
            
        Returns:
            Dependency analysis results
        """
        logger.info("Analyzing project dependencies")
        
        # Separate by language
        python_files = [f for f in file_index if f.get('extension') == '.py']
        js_files = [f for f in file_index if f.get('extension') in ['.js', '.ts', '.jsx', '.tsx']]
        
        # Analyze Python dependencies
        python_analysis = self._analyze_python_dependencies(python_files, file_index)
        
        # Analyze JavaScript dependencies
        js_analysis = self._analyze_js_dependencies(js_files, file_index)
        
        return {
            'python': python_analysis,
            'javascript': js_analysis,
            'summary': self._generate_summary(python_analysis, js_analysis)
        }
    
    def _analyze_python_dependencies(self, python_files: List[Dict], 
                                    all_files: List[Dict]) -> Dict[str, Any]:
        """Analyze Python dependencies."""
        imports = set()
        import_counts = defaultdict(int)
        
        # Extract all imports
        for file in python_files:
            content = file.get('content', '')
            if content:
                file_imports = self._extract_python_imports(content)
                imports.update(file_imports)
                for imp in file_imports:
                    import_counts[imp] += 1
        
        # Check for requirements.txt
        requirements_file = next(
            (f for f in all_files if f.get('name') == 'requirements.txt'), 
            None
        )
        
        declared_packages = set()
        if requirements_file:
            declared_packages = self._parse_requirements(
                requirements_file.get('content', '')
            )
        
        # Find missing and unused
        missing = self._find_missing_packages(imports, declared_packages)
        unused = declared_packages - imports if declared_packages else set()
        
        return {
            'total_imports': len(imports),
            'unique_packages': list(imports),
            'import_frequency': dict(import_counts),
            'declared_packages': list(declared_packages),
            'missing_packages': list(missing),
            'unused_packages': list(unused),
            'has_requirements_file': requirements_file is not None,
            'suggestions': self._generate_python_suggestions(imports, declared_packages)
        }
    
    def _analyze_js_dependencies(self, js_files: List[Dict], 
                                 all_files: List[Dict]) -> Dict[str, Any]:
        """Analyze JavaScript/Node.js dependencies."""
        imports = set()
        import_counts = defaultdict(int)
        
        # Extract all imports
        for file in js_files:
            content = file.get('content', '')
            if content:
                file_imports = self._extract_js_imports(content)
                imports.update(file_imports)
                for imp in file_imports:
                    import_counts[imp] += 1
        
        # Check for package.json
        package_file = next(
            (f for f in all_files if f.get('name') == 'package.json'), 
            None
        )
        
        declared_packages = set()
        if package_file:
            declared_packages = self._parse_package_json(
                package_file.get('content', '')
            )
        
        # Find missing and unused
        missing = imports - declared_packages if declared_packages else imports
        unused = declared_packages - imports if declared_packages else set()
        
        return {
            'total_imports': len(imports),
            'unique_packages': list(imports),
            'import_frequency': dict(import_counts),
            'declared_packages': list(declared_packages),
            'missing_packages': list(missing),
            'unused_packages': list(unused),
            'has_package_json': package_file is not None,
            'suggestions': self._generate_js_suggestions(imports, declared_packages)
        }
    
    def _extract_python_imports(self, content: str) -> Set[str]:
        """Extract Python import statements."""
        imports = set()
        
        # Match: import package
        import_pattern = r'^\s*import\s+([a-zA-Z_][a-zA-Z0-9_]*)'
        # Match: from package import ...
        from_pattern = r'^\s*from\s+([a-zA-Z_][a-zA-Z0-9_]*)'
        
        for line in content.split('\n'):
            # Skip comments
            if line.strip().startswith('#'):
                continue
            
            import_match = re.match(import_pattern, line)
            if import_match:
                package = import_match.group(1)
                # Get base package name
                base_package = package.split('.')[0]
                if not base_package.startswith('_'):
                    imports.add(base_package)
            
            from_match = re.match(from_pattern, line)
            if from_match:
                package = from_match.group(1)
                base_package = package.split('.')[0]
                if not base_package.startswith('_'):
                    imports.add(base_package)
        
        # Filter out standard library
        stdlib = {'os', 'sys', 're', 'json', 'time', 'datetime', 'collections', 
                 'itertools', 'functools', 'typing', 'pathlib', 'logging'}
        return imports - stdlib
    
    def _extract_js_imports(self, content: str) -> Set[str]:
        """Extract JavaScript/TypeScript import statements."""
        imports = set()
        
        # Match: import ... from 'package'
        import_pattern = r"import\s+.*?\s+from\s+['\"]([^'\"./][^'\"]*)['\"]"
        # Match: require('package')
        require_pattern = r"require\(['\"]([^'\"./][^'\"]*)['\"]\)"
        
        for match in re.finditer(import_pattern, content):
            package = match.group(1)
            # Get base package (before /)
            base_package = package.split('/')[0]
            if base_package.startswith('@'):
                # Scoped package like @angular/core
                parts = package.split('/')
                if len(parts) >= 2:
                    base_package = f"{parts[0]}/{parts[1]}"
            imports.add(base_package)
        
        for match in re.finditer(require_pattern, content):
            package = match.group(1)
            base_package = package.split('/')[0]
            if base_package.startswith('@'):
                parts = package.split('/')
                if len(parts) >= 2:
                    base_package = f"{parts[0]}/{parts[1]}"
            imports.add(base_package)
        
        return imports
    
    def _parse_requirements(self, content: str) -> Set[str]:
        """Parse requirements.txt file."""
        packages = set()
        
        for line in content.split('\n'):
            line = line.strip()
            if line and not line.startswith('#'):
                # Remove version specifiers
                package = re.split(r'[=<>!]', line)[0].strip()
                if package:
                    packages.add(package)
        
        return packages
    
    def _parse_package_json(self, content: str) -> Set[str]:
        """Parse package.json file."""
        packages = set()
        
        try:
            import json
            data = json.loads(content)
            
            # Get dependencies
            deps = data.get('dependencies', {})
            dev_deps = data.get('devDependencies', {})
            
            packages.update(deps.keys())
            packages.update(dev_deps.keys())
        
        except Exception as e:
            logger.error(f"Error parsing package.json: {str(e)}")
        
        return packages
    
    def _find_missing_packages(self, imports: Set[str], declared: Set[str]) -> Set[str]:
        """Find packages that are imported but not declared."""
        if not declared:
            return imports
        
        # Normalize package names (handle different naming conventions)
        normalized_declared = {pkg.lower().replace('-', '_').replace('_', '') 
                              for pkg in declared}
        
        missing = set()
        for imp in imports:
            normalized_imp = imp.lower().replace('-', '_').replace('_', '')
            if normalized_imp not in normalized_declared:
                missing.add(imp)
        
        return missing
    
    def _generate_python_suggestions(self, imports: Set[str], 
                                    declared: Set[str]) -> List[str]:
        """Generate suggestions for Python dependencies."""
        suggestions = []
        
        if not declared:
            suggestions.append("Create a requirements.txt file to manage dependencies")
            if imports:
                suggestions.append(f"Add {len(imports)} imported packages to requirements.txt")
        else:
            missing = self._find_missing_packages(imports, declared)
            if missing:
                suggestions.append(f"Add {len(missing)} missing packages to requirements.txt: {', '.join(list(missing)[:3])}")
            
            unused = declared - imports
            if len(unused) > 3:
                suggestions.append(f"Consider removing {len(unused)} unused packages from requirements.txt")
        
        return suggestions
    
    def _generate_js_suggestions(self, imports: Set[str], 
                                declared: Set[str]) -> List[str]:
        """Generate suggestions for JavaScript dependencies."""
        suggestions = []
        
        if not declared:
            suggestions.append("Create a package.json file to manage dependencies")
        else:
            missing = imports - declared
            if missing:
                suggestions.append(f"Run: npm install {' '.join(list(missing)[:3])}")
            
            unused = declared - imports
            if len(unused) > 3:
                suggestions.append(f"Consider removing {len(unused)} unused packages")
        
        return suggestions
    
    def _generate_summary(self, python_analysis: Dict, js_analysis: Dict) -> str:
        """Generate overall summary."""
        parts = []
        
        if python_analysis['total_imports'] > 0:
            parts.append(f"Python: {python_analysis['total_imports']} imports")
            if python_analysis['missing_packages']:
                parts.append(f"({len(python_analysis['missing_packages'])} missing)")
        
        if js_analysis['total_imports'] > 0:
            parts.append(f"JavaScript: {js_analysis['total_imports']} imports")
            if js_analysis['missing_packages']:
                parts.append(f"({len(js_analysis['missing_packages'])} missing)")
        
        return ", ".join(parts) if parts else "No dependencies detected"


def analyze_project_dependencies(file_index: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Convenience function to analyze project dependencies.
    
    Args:
        file_index: File index from scanner
        
    Returns:
        Dependency analysis results
    """
    analyzer = DependencyAnalyzer()
    return analyzer.analyze_dependencies(file_index)
