"""
Code Analyzer Service - Analyzes code for errors, issues, and improvements.
This is an ADD-ONLY module that doesn't affect existing functionality.
"""
import logging
import ast
import re
from typing import Dict, List, Any, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class CodeIssue:
    """Represents a code issue found during analysis."""
    severity: str  # 'error', 'warning', 'info'
    line_number: Optional[int]
    message: str
    suggestion: Optional[str] = None
    code_snippet: Optional[str] = None


class CodeAnalyzer:
    """
    Analyzes code files for errors, issues, and potential improvements.
    READ-ONLY - never modifies files.
    """
    
    def __init__(self):
        """Initialize code analyzer."""
        self.supported_languages = {
            '.py': self._analyze_python,
            '.js': self._analyze_javascript,
            '.ts': self._analyze_javascript,  # Similar analysis
            # Can be extended for other languages
        }
    
    def analyze_file(self, file_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze a single code file.
        
        Args:
            file_info: File information dictionary from scanner
            
        Returns:
            Analysis result with issues and suggestions
        """
        extension = file_info.get('extension', '')
        content = file_info.get('content')
        
        if not content:
            return {
                'analyzed': False,
                'reason': 'No content available',
                'issues': []
            }
        
        if extension not in self.supported_languages:
            return {
                'analyzed': False,
                'reason': f'Language not supported: {extension}',
                'issues': []
            }
        
        try:
            analyzer_func = self.supported_languages[extension]
            issues = analyzer_func(content, file_info)
            
            return {
                'analyzed': True,
                'file_path': file_info.get('relative_path'),
                'language': extension,
                'issues': [self._issue_to_dict(issue) for issue in issues],
                'issue_count': {
                    'errors': sum(1 for i in issues if i.severity == 'error'),
                    'warnings': sum(1 for i in issues if i.severity == 'warning'),
                    'info': sum(1 for i in issues if i.severity == 'info')
                }
            }
        
        except Exception as e:
            logger.error(f"Error analyzing file: {str(e)}")
            return {
                'analyzed': False,
                'reason': f'Analysis error: {str(e)}',
                'issues': []
            }
    
    def _analyze_python(self, content: str, file_info: Dict[str, Any]) -> List[CodeIssue]:
        """Analyze Python code."""
        issues = []
        
        # Try to parse the AST
        try:
            tree = ast.parse(content)
            
            # Check for common issues
            issues.extend(self._check_python_imports(tree, content))
            issues.extend(self._check_python_functions(tree, content))
            issues.extend(self._check_python_style(content))
            
        except SyntaxError as e:
            issues.append(CodeIssue(
                severity='error',
                line_number=e.lineno,
                message=f'Syntax Error: {e.msg}',
                suggestion='Fix the syntax error before running the code'
            ))
        
        return issues
    
    def _check_python_imports(self, tree: ast.AST, content: str) -> List[CodeIssue]:
        """Check Python imports for issues."""
        issues = []
        imports = []
        
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append((alias.name, node.lineno))
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append((node.module, node.lineno))
        
        # Check for unused imports (basic check)
        lines = content.split('\n')
        for import_name, line_num in imports:
            # Simple heuristic: check if import name appears elsewhere in code
            import_base = import_name.split('.')[0]
            usage_count = sum(1 for line in lines if import_base in line)
            
            if usage_count == 1:  # Only appears in import line
                issues.append(CodeIssue(
                    severity='warning',
                    line_number=line_num,
                    message=f'Potentially unused import: {import_name}',
                    suggestion='Remove unused imports to keep code clean'
                ))
        
        return issues
    
    def _check_python_functions(self, tree: ast.AST, content: str) -> List[CodeIssue]:
        """Check Python functions for issues."""
        issues = []
        
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                # Check for missing docstrings
                if not ast.get_docstring(node):
                    issues.append(CodeIssue(
                        severity='info',
                        line_number=node.lineno,
                        message=f'Function "{node.name}" missing docstring',
                        suggestion='Add a docstring to document the function purpose and parameters'
                    ))
                
                # Check for too many arguments
                if len(node.args.args) > 5:
                    issues.append(CodeIssue(
                        severity='warning',
                        line_number=node.lineno,
                        message=f'Function "{node.name}" has {len(node.args.args)} parameters',
                        suggestion='Consider refactoring to reduce parameter count or use a config object'
                    ))
        
        return issues
    
    def _check_python_style(self, content: str) -> List[CodeIssue]:
        """Check Python code style."""
        issues = []
        lines = content.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Check line length
            if len(line) > 120:
                issues.append(CodeIssue(
                    severity='info',
                    line_number=i,
                    message=f'Line too long ({len(line)} characters)',
                    suggestion='Break long lines for better readability (PEP 8 recommends max 79-120 chars)'
                ))
            
            # Check for print statements (potential debug code)
            if 'print(' in line and not line.strip().startswith('#'):
                issues.append(CodeIssue(
                    severity='info',
                    line_number=i,
                    message='Print statement found',
                    suggestion='Consider using logging instead of print for production code'
                ))
        
        return issues
    
    def _analyze_javascript(self, content: str, file_info: Dict[str, Any]) -> List[CodeIssue]:
        """Analyze JavaScript/TypeScript code."""
        issues = []
        lines = content.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Check for console.log (debug code)
            if 'console.log' in line and not line.strip().startswith('//'):
                issues.append(CodeIssue(
                    severity='info',
                    line_number=i,
                    message='console.log found',
                    suggestion='Remove console.log statements before production'
                ))
            
            # Check for var usage (old style)
            if re.search(r'\bvar\s+', line):
                issues.append(CodeIssue(
                    severity='warning',
                    line_number=i,
                    message='Using "var" keyword',
                    suggestion='Use "let" or "const" instead of "var" for better scoping'
                ))
            
            # Check for == instead of ===
            if '==' in line and '===' not in line and '!=' in line and '!==' not in line:
                issues.append(CodeIssue(
                    severity='warning',
                    line_number=i,
                    message='Using loose equality (==)',
                    suggestion='Use strict equality (===) to avoid type coercion issues'
                ))
        
        return issues
    
    def _issue_to_dict(self, issue: CodeIssue) -> Dict[str, Any]:
        """Convert CodeIssue to dictionary."""
        return {
            'severity': issue.severity,
            'line_number': issue.line_number,
            'message': issue.message,
            'suggestion': issue.suggestion,
            'code_snippet': issue.code_snippet
        }
    
    def analyze_codebase(self, file_index: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyze entire codebase.
        
        Args:
            file_index: List of file information from scanner
            
        Returns:
            Comprehensive analysis results
        """
        code_files = [f for f in file_index if f['type'] == 'code']
        
        results = []
        total_issues = {'errors': 0, 'warnings': 0, 'info': 0}
        
        for file_info in code_files:
            analysis = self.analyze_file(file_info)
            
            if analysis['analyzed']:
                results.append(analysis)
                counts = analysis['issue_count']
                total_issues['errors'] += counts['errors']
                total_issues['warnings'] += counts['warnings']
                total_issues['info'] += counts['info']
        
        return {
            'files_analyzed': len(results),
            'total_files': len(code_files),
            'total_issues': total_issues,
            'file_results': results,
            'summary': self._generate_summary(results, total_issues)
        }
    
    def _generate_summary(self, results: List[Dict[str, Any]], total_issues: Dict[str, int]) -> str:
        """Generate a human-readable summary."""
        if not results:
            return "No code files analyzed."
        
        summary_parts = [
            f"Analyzed {len(results)} code files.",
            f"Found {total_issues['errors']} errors, {total_issues['warnings']} warnings, and {total_issues['info']} suggestions."
        ]
        
        if total_issues['errors'] > 0:
            summary_parts.append("⚠️ Critical errors found that need immediate attention.")
        elif total_issues['warnings'] > 0:
            summary_parts.append("⚠️ Some warnings found that should be reviewed.")
        else:
            summary_parts.append("✅ No critical issues found!")
        
        return " ".join(summary_parts)


def analyze_code_file(file_info: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convenience function to analyze a single code file.
    
    Args:
        file_info: File information dictionary
        
    Returns:
        Analysis result
    """
    analyzer = CodeAnalyzer()
    return analyzer.analyze_file(file_info)


def analyze_codebase(file_index: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Convenience function to analyze entire codebase.
    
    Args:
        file_index: File index from scanner
        
    Returns:
        Comprehensive analysis results
    """
    analyzer = CodeAnalyzer()
    return analyzer.analyze_codebase(file_index)
