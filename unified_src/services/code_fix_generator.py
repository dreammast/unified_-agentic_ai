"""
Code Fix Generator - Generates actual code fixes using LLM.
This is an enhancement to the Folder & Code Analysis module.
"""
import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)


class CodeFixGenerator:
    """
    Generates code fixes for detected issues using LLM.
    Creates before/after comparisons without modifying original files.
    """
    
    def __init__(self, llm):
        """Initialize the code fix generator."""
        self.llm = llm
    
    def generate_fix(self, file_info: Dict[str, Any], issue: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate a fix for a specific code issue.
        
        Args:
            file_info: File information from scanner
            issue: Issue information from analyzer
            
        Returns:
            Dictionary with fix details
        """
        try:
            file_path = file_info.get('relative_path', 'unknown')
            file_content = file_info.get('content', '')
            language = self._detect_language(file_info.get('extension', ''))
            
            # Extract context around the issue
            line_number = issue.get('line_number')
            context = self._extract_context(file_content, line_number)
            
            # Generate fix using LLM
            prompt = f"""You are an expert code fixer. Fix the following code issue.

File: {file_path}
Language: {language}
Issue: {issue.get('message', '')}
Line {line_number}: {issue.get('code_snippet', '')}

Context:
{context}

Provide:
1. The exact fixed code (just the corrected lines)
2. Brief explanation of the fix
3. Why this fix works

Format your response as:
FIXED_CODE:
[corrected code here]

EXPLANATION:
[explanation here]
"""
            
            response = self.llm.invoke(prompt)
            fix_text = response.content
            
            # Parse the response
            fixed_code, explanation = self._parse_fix_response(fix_text)
            
            return {
                'success': True,
                'file_path': file_path,
                'line_number': line_number,
                'original_code': context,
                'fixed_code': fixed_code,
                'explanation': explanation,
                'issue': issue.get('message', '')
            }
        
        except Exception as e:
            logger.error(f"Error generating fix: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def generate_fixes_for_file(self, file_info: Dict[str, Any], 
                                issues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate fixes for all issues in a file."""
        fixes = []
        
        # Only fix errors and warnings, skip info
        critical_issues = [
            issue for issue in issues 
            if issue.get('severity') in ['error', 'warning']
        ]
        
        for issue in critical_issues[:5]:  # Limit to top 5 issues
            fix = self.generate_fix(file_info, issue)
            if fix.get('success'):
                fixes.append(fix)
        
        return fixes
    
    def _detect_language(self, extension: str) -> str:
        """Detect programming language from extension."""
        lang_map = {
            '.py': 'Python',
            '.js': 'JavaScript',
            '.ts': 'TypeScript',
            '.java': 'Java',
            '.cpp': 'C++',
            '.c': 'C',
            '.go': 'Go',
            '.rs': 'Rust',
            '.rb': 'Ruby',
            '.php': 'PHP'
        }
        return lang_map.get(extension, 'Unknown')
    
    def _extract_context(self, content: str, line_number: Optional[int], 
                        context_lines: int = 5) -> str:
        """Extract code context around the issue line."""
        if not line_number or not content:
            return content[:500]  # Return first 500 chars if no line number
        
        lines = content.split('\n')
        start = max(0, line_number - context_lines - 1)
        end = min(len(lines), line_number + context_lines)
        
        context_lines_list = lines[start:end]
        
        # Add line numbers
        numbered_lines = [
            f"{i+start+1:4d} | {line}" 
            for i, line in enumerate(context_lines_list)
        ]
        
        return '\n'.join(numbered_lines)
    
    def _parse_fix_response(self, response: str) -> tuple:
        """Parse LLM response to extract fixed code and explanation."""
        fixed_code = ""
        explanation = ""
        
        if "FIXED_CODE:" in response:
            parts = response.split("FIXED_CODE:")
            if len(parts) > 1:
                code_part = parts[1].split("EXPLANATION:")[0].strip()
                fixed_code = code_part
        
        if "EXPLANATION:" in response:
            parts = response.split("EXPLANATION:")
            if len(parts) > 1:
                explanation = parts[1].strip()
        
        # Fallback if parsing fails
        if not fixed_code:
            fixed_code = response[:500]
        if not explanation:
            explanation = "Fix generated by AI analysis"
        
        return fixed_code, explanation


def generate_code_fix(llm, file_info: Dict[str, Any], issue: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convenience function to generate a code fix.
    
    Args:
        llm: Language model instance
        file_info: File information
        issue: Issue to fix
        
    Returns:
        Fix details
    """
    generator = CodeFixGenerator(llm)
    return generator.generate_fix(file_info, issue)
