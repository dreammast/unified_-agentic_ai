"""
Security Scanner - Detects security vulnerabilities in code.
This is an enhancement to the Folder & Code Analysis module.
"""
import logging
import re
from typing import Dict, List, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class SecurityIssue:
    """Represents a security vulnerability."""
    severity: str  # 'critical', 'high', 'medium', 'low'
    category: str  # 'hardcoded_secret', 'sql_injection', 'xss', etc.
    file_path: str
    line_number: int
    description: str
    recommendation: str
    code_snippet: str


class SecurityScanner:
    """
    Scans code for common security vulnerabilities.
    Detects hardcoded secrets, injection risks, and insecure patterns.
    """
    
    def __init__(self):
        """Initialize the security scanner."""
        self.patterns = self._load_security_patterns()
    
    def scan_files(self, file_index: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Scan all files for security vulnerabilities.
        
        Args:
            file_index: List of file information from scanner
            
        Returns:
            Security scan results
        """
        logger.info("Starting security scan")
        
        all_issues = []
        files_scanned = 0
        
        for file_info in file_index:
            if file_info.get('type') == 'code':
                issues = self.scan_file(file_info)
                all_issues.extend(issues)
                if issues:
                    files_scanned += 1
        
        # Categorize by severity
        critical = [i for i in all_issues if i.severity == 'critical']
        high = [i for i in all_issues if i.severity == 'high']
        medium = [i for i in all_issues if i.severity == 'medium']
        low = [i for i in all_issues if i.severity == 'low']
        
        return {
            'total_issues': len(all_issues),
            'files_with_issues': files_scanned,
            'issues_by_severity': {
                'critical': len(critical),
                'high': len(high),
                'medium': len(medium),
                'low': len(low)
            },
            'all_issues': [self._issue_to_dict(i) for i in all_issues],
            'summary': self._generate_summary(all_issues)
        }
    
    def scan_file(self, file_info: Dict[str, Any]) -> List[SecurityIssue]:
        """Scan a single file for security issues."""
        content = file_info.get('content', '')
        if not content:
            return []
        
        file_path = file_info.get('relative_path', 'unknown')
        extension = file_info.get('extension', '')
        
        issues = []
        
        # Check for hardcoded secrets
        issues.extend(self._check_hardcoded_secrets(content, file_path))
        
        # Check for SQL injection risks
        if extension in ['.py', '.js', '.php', '.java']:
            issues.extend(self._check_sql_injection(content, file_path))
        
        # Check for XSS vulnerabilities
        if extension in ['.js', '.jsx', '.tsx', '.html']:
            issues.extend(self._check_xss(content, file_path))
        
        # Check for insecure functions
        issues.extend(self._check_insecure_functions(content, file_path, extension))
        
        # Check for exposed secrets in .env files
        if file_info.get('name', '').startswith('.env'):
            issues.extend(self._check_env_file(content, file_path))
        
        return issues
    
    def _check_hardcoded_secrets(self, content: str, file_path: str) -> List[SecurityIssue]:
        """Check for hardcoded passwords, API keys, tokens."""
        issues = []
        lines = content.split('\n')
        
        # Patterns for secrets
        secret_patterns = [
            (r'password\s*=\s*["\']([^"\']{8,})["\']', 'Hardcoded password', 'critical'),
            (r'api[_-]?key\s*=\s*["\']([^"\']{20,})["\']', 'Hardcoded API key', 'critical'),
            (r'secret[_-]?key\s*=\s*["\']([^"\']{20,})["\']', 'Hardcoded secret key', 'critical'),
            (r'token\s*=\s*["\']([^"\']{20,})["\']', 'Hardcoded token', 'critical'),
            (r'aws[_-]?access[_-]?key', 'AWS access key', 'critical'),
            (r'private[_-]?key\s*=', 'Private key', 'critical'),
        ]
        
        for i, line in enumerate(lines, 1):
            # Skip comments
            if line.strip().startswith(('#', '//', '/*')):
                continue
            
            for pattern, description, severity in secret_patterns:
                if re.search(pattern, line, re.IGNORECASE):
                    issues.append(SecurityIssue(
                        severity=severity,
                        category='hardcoded_secret',
                        file_path=file_path,
                        line_number=i,
                        description=f'{description} detected',
                        recommendation='Use environment variables or secure vaults instead',
                        code_snippet=line.strip()
                    ))
        
        return issues
    
    def _check_sql_injection(self, content: str, file_path: str) -> List[SecurityIssue]:
        """Check for SQL injection vulnerabilities."""
        issues = []
        lines = content.split('\n')
        
        # Patterns for SQL injection risks
        sql_patterns = [
            (r'execute\(["\'].*%s.*["\']', 'String formatting in SQL query'),
            (r'execute\(["\'].*\+.*["\']', 'String concatenation in SQL query'),
            (r'execute\(f["\']', 'F-string in SQL query'),
            (r'\.format\(.*\).*execute', 'Format string in SQL query'),
        ]
        
        for i, line in enumerate(lines, 1):
            for pattern, description in sql_patterns:
                if re.search(pattern, line, re.IGNORECASE):
                    issues.append(SecurityIssue(
                        severity='high',
                        category='sql_injection',
                        file_path=file_path,
                        line_number=i,
                        description=f'Potential SQL injection: {description}',
                        recommendation='Use parameterized queries or ORM instead',
                        code_snippet=line.strip()
                    ))
        
        return issues
    
    def _check_xss(self, content: str, file_path: str) -> List[SecurityIssue]:
        """Check for XSS vulnerabilities."""
        issues = []
        lines = content.split('\n')
        
        # Patterns for XSS risks
        xss_patterns = [
            (r'innerHTML\s*=', 'Direct innerHTML assignment'),
            (r'dangerouslySetInnerHTML', 'Dangerous HTML injection'),
            (r'document\.write\(', 'document.write usage'),
            (r'eval\(', 'eval() usage'),
        ]
        
        for i, line in enumerate(lines, 1):
            for pattern, description in xss_patterns:
                if re.search(pattern, line):
                    issues.append(SecurityIssue(
                        severity='high',
                        category='xss',
                        file_path=file_path,
                        line_number=i,
                        description=f'Potential XSS: {description}',
                        recommendation='Sanitize user input and use safe DOM methods',
                        code_snippet=line.strip()
                    ))
        
        return issues
    
    def _check_insecure_functions(self, content: str, file_path: str, 
                                  extension: str) -> List[SecurityIssue]:
        """Check for insecure function usage."""
        issues = []
        lines = content.split('\n')
        
        # Python insecure functions
        if extension == '.py':
            patterns = [
                (r'\bpickle\.loads?\(', 'Pickle deserialization', 'high'),
                (r'\bexec\(', 'exec() usage', 'high'),
                (r'\b__import__\(', 'Dynamic import', 'medium'),
                (r'shell\s*=\s*True', 'Shell=True in subprocess', 'high'),
            ]
        # JavaScript insecure functions
        elif extension in ['.js', '.ts']:
            patterns = [
                (r'new Function\(', 'Function constructor', 'high'),
                (r'setTimeout\(["\']', 'setTimeout with string', 'medium'),
                (r'setInterval\(["\']', 'setInterval with string', 'medium'),
            ]
        else:
            patterns = []
        
        for i, line in enumerate(lines, 1):
            for pattern, description, severity in patterns:
                if re.search(pattern, line):
                    issues.append(SecurityIssue(
                        severity=severity,
                        category='insecure_function',
                        file_path=file_path,
                        line_number=i,
                        description=f'Insecure function: {description}',
                        recommendation='Use safer alternatives',
                        code_snippet=line.strip()
                    ))
        
        return issues
    
    def _check_env_file(self, content: str, file_path: str) -> List[SecurityIssue]:
        """Check .env files for exposed secrets."""
        issues = []
        
        # .env files should never be committed
        issues.append(SecurityIssue(
            severity='high',
            category='exposed_secrets',
            file_path=file_path,
            line_number=1,
            description='.env file detected in repository',
            recommendation='Add .env to .gitignore and use .env.example instead',
            code_snippet='.env file'
        ))
        
        return issues
    
    def _load_security_patterns(self) -> Dict:
        """Load security check patterns."""
        return {
            'secrets': ['password', 'api_key', 'secret_key', 'token'],
            'injection': ['execute', 'query', 'eval'],
            'xss': ['innerHTML', 'dangerouslySetInnerHTML']
        }
    
    def _issue_to_dict(self, issue: SecurityIssue) -> Dict[str, Any]:
        """Convert SecurityIssue to dictionary."""
        return {
            'severity': issue.severity,
            'category': issue.category,
            'file_path': issue.file_path,
            'line_number': issue.line_number,
            'description': issue.description,
            'recommendation': issue.recommendation,
            'code_snippet': issue.code_snippet
        }
    
    def _generate_summary(self, issues: List[SecurityIssue]) -> str:
        """Generate security scan summary."""
        if not issues:
            return "✅ No security issues detected"
        
        critical = sum(1 for i in issues if i.severity == 'critical')
        high = sum(1 for i in issues if i.severity == 'high')
        
        if critical > 0:
            return f"🚨 {critical} critical security issues found! Immediate action required."
        elif high > 0:
            return f"⚠️ {high} high-severity security issues found. Review recommended."
        else:
            return f"ℹ️ {len(issues)} low/medium security issues found."


def scan_for_security_issues(file_index: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Convenience function to scan for security vulnerabilities.
    
    Args:
        file_index: File index from scanner
        
    Returns:
        Security scan results
    """
    scanner = SecurityScanner()
    return scanner.scan_files(file_index)
