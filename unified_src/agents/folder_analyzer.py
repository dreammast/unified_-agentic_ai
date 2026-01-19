"""
Folder & Codebase Analysis Agent - LangGraph implementation.
This is an ADD-ONLY module that doesn't affect existing functionality.
"""
import logging
from typing import Dict, Any
from langgraph.graph import StateGraph, START, END

from unified_src.services.states import FolderAnalysisState
from unified_src.services.folder_scanner import FolderScanner
from unified_src.services.content_classifier import ContentClassifier, ContentType
from unified_src.services.code_analyzer import CodeAnalyzer
from unified_src.services.dependency_analyzer import DependencyAnalyzer
from unified_src.services.security_scanner import SecurityScanner
from unified_src.services.code_fix_generator import CodeFixGenerator

logger = logging.getLogger(__name__)


class FolderAnalyzerNode:
    """LangGraph node for folder and codebase analysis."""
    
    def __init__(self, llm):
        """Initialize the folder analyzer node."""
        self.llm = llm
        self.scanner = FolderScanner()
        self.classifier = ContentClassifier()
        self.code_analyzer = CodeAnalyzer()
        self.dependency_analyzer = DependencyAnalyzer()
        self.security_scanner = SecurityScanner()
        self.fix_generator = CodeFixGenerator(llm)
    
    def scan_folder(self, state: FolderAnalysisState) -> Dict[str, Any]:
        """Scan folder and build file index."""
        folder_path = state.get("folder_path")
        
        if not folder_path:
            state["error"] = "No folder path provided"
            return state
        
        logger.info(f"Scanning folder: {folder_path}")
        
        try:
            result = self.scanner.scan_folder(folder_path, recursive=True)
            
            if "error" in result:
                state["error"] = result["error"]
                return state
            
            state["file_index"] = result["file_index"]
            state["scan_stats"] = result["stats"]
            
            logger.info(f"Scanned {result['stats']['total_files']} files")
            return state
        
        except Exception as e:
            logger.error(f"Error scanning folder: {str(e)}")
            state["error"] = f"Failed to scan folder: {str(e)}"
            return state
    
    def classify_content(self, state: FolderAnalysisState) -> Dict[str, Any]:
        """Classify folder content type."""
        file_index = state.get("file_index", [])
        scan_stats = state.get("scan_stats", {})
        
        if not file_index:
            state["error"] = "No files to classify"
            return state
        
        logger.info("Classifying content type")
        
        try:
            classification = self.classifier.classify(file_index, scan_stats)
            
            state["content_type"] = classification["content_type"].value
            state["classification"] = classification
            
            logger.info(f"Classified as: {classification['content_type'].value}")
            return state
        
        except Exception as e:
            logger.error(f"Error classifying content: {str(e)}")
            state["error"] = f"Failed to classify content: {str(e)}"
            return state
    
    def analyze_code(self, state: FolderAnalysisState) -> Dict[str, Any]:
        """Analyze code files if content is a codebase."""
        content_type = state.get("content_type")
        file_index = state.get("file_index", [])
        
        # Only analyze if it's a codebase or hybrid
        if content_type not in ["codebase", "hybrid"]:
            logger.info("Skipping code analysis - not a codebase")
            return state
        
        logger.info("Analyzing code files")
        
        try:
            analysis = self.code_analyzer.analyze_codebase(file_index)
            state["code_analysis"] = analysis
            
            logger.info(f"Analyzed {analysis['files_analyzed']} code files")
            return state
        
        except Exception as e:
            logger.error(f"Error analyzing code: {str(e)}")
            # Don't fail the whole process, just skip code analysis
            state["code_analysis"] = {"error": str(e)}
            return state
    
    def analyze_dependencies(self, state: FolderAnalysisState) -> Dict[str, Any]:
        """Analyze project dependencies."""
        file_index = state.get("file_index", [])
        
        if not file_index:
            return state
        
        logger.info("Analyzing dependencies")
        
        try:
            dep_analysis = self.dependency_analyzer.analyze_dependencies(file_index)
            state["dependency_analysis"] = dep_analysis
            
            logger.info("Dependency analysis complete")
            return state
        
        except Exception as e:
            logger.error(f"Error analyzing dependencies: {str(e)}")
            state["dependency_analysis"] = {"error": str(e)}
            return state
    
    def scan_security(self, state: FolderAnalysisState) -> Dict[str, Any]:
        """Scan for security vulnerabilities."""
        file_index = state.get("file_index", [])
        
        if not file_index:
            return state
        
        logger.info("Scanning for security issues")
        
        try:
            security_scan = self.security_scanner.scan_files(file_index)
            state["security_scan"] = security_scan
            
            logger.info(f"Security scan complete: {security_scan['total_issues']} issues found")
            return state
        
        except Exception as e:
            logger.error(f"Error scanning security: {str(e)}")
            state["security_scan"] = {"error": str(e)}
            return state
    
    def generate_fixes(self, state: FolderAnalysisState) -> Dict[str, Any]:
        """Generate AI-powered fixes for critical code issues."""
        code_analysis = state.get("code_analysis", {})
        file_index = state.get("file_index", [])
        
        if not code_analysis or not file_index:
            return state
        
        logger.info("Generating code fixes")
        
        try:
            fixes = []
            file_results = code_analysis.get("file_results", [])
            
            # Generate fixes for files with errors/warnings (limit to top 3 files)
            for file_result in file_results[:3]:
                file_path = file_result.get("file_path")
                issues = file_result.get("issues", [])
                
                # Find the corresponding file info
                file_info = next(
                    (f for f in file_index if f.get("relative_path") == file_path),
                    None
                )
                
                if file_info and issues:
                    # Generate fixes for critical issues only
                    critical_issues = [i for i in issues if i.get("severity") in ["error", "warning"]]
                    file_fixes = self.fix_generator.generate_fixes_for_file(file_info, critical_issues)
                    fixes.extend(file_fixes)
            
            state["generated_fixes"] = fixes
            logger.info(f"Generated {len(fixes)} code fixes")
            return state
        
        except Exception as e:
            logger.error(f"Error generating fixes: {str(e)}")
            state["generated_fixes"] = []
            return state
    
    def route_query(self, state: FolderAnalysisState) -> Dict[str, Any]:
        """Determine query type based on user query."""
        user_query = state.get("user_query")
        
        # Skip routing if no query provided
        if not user_query:
            return state
        
        # Safely convert to lowercase
        user_query_lower = user_query.lower()
        
        # Code-related keywords
        code_keywords = [
            'error', 'fix', 'bug', 'refactor', 'function', 'class', 
            'import', 'syntax', 'debug', 'issue', 'warning'
        ]
        
        # Document keywords
        doc_keywords = [
            'summarize', 'summary', 'explain', 'what is', 'overview',
            'documentation', 'readme', 'describe'
        ]
        
        # Determine query type
        if any(kw in user_query_lower for kw in code_keywords):
            state["query_type"] = "code_related"
        elif any(kw in user_query_lower for kw in doc_keywords):
            state["query_type"] = "document_related"
        else:
            state["query_type"] = "general"
        
        logger.info(f"Query type: {state['query_type']}")
        return state
    
    def answer_query(self, state: FolderAnalysisState) -> Dict[str, Any]:
        """Generate answer based on query type and folder content."""
        user_query = state.get("user_query")
        query_type = state.get("query_type", "general")
        content_type = state.get("content_type")
        classification = state.get("classification", {})
        code_analysis = state.get("code_analysis", {})
        file_index = state.get("file_index", [])
        
        if not user_query:
            return state
        
        logger.info(f"Answering {query_type} query")
        
        try:
            # Build context based on query type
            context = self._build_context(
                query_type, content_type, classification, 
                code_analysis, file_index
            )
            
            # Generate answer using LLM
            prompt = f"""You are an expert code and project analyst. Answer the user's question based on the ACTUAL folder contents provided below.

IMPORTANT INSTRUCTIONS:
1. Use ONLY the actual code and files shown in the context below
2. DO NOT generate example code or hypothetical scenarios
3. Reference specific files, line numbers, and code snippets from the actual project
4. If asked about code, show the ACTUAL code from the files provided
5. Be specific and factual based on what you see in the folder

Folder Analysis (ACTUAL PROJECT DATA):
{context}

User Question: {user_query}

Provide a detailed answer based on the ACTUAL files and code shown above. Reference specific files and code snippets. Do not make up examples."""
            
            response = self.llm.invoke(prompt)
            state["answer"] = response.content
            
            # Generate suggestions if it's code-related
            if query_type == "code_related" and code_analysis:
                state["suggestions"] = self._generate_suggestions(code_analysis)
            
            logger.info("Answer generated successfully")
            return state
        
        except Exception as e:
            logger.error(f"Error generating answer: {str(e)}")
            state["error"] = f"Failed to generate answer: {str(e)}"
            return state
    
    def _build_context(self, query_type: str, content_type: str, 
                      classification: Dict, code_analysis: Dict, 
                      file_index: list) -> str:
        """Build context string for LLM with ACTUAL file contents."""
        context_parts = []
        
        # Basic info
        context_parts.append(f"Content Type: {content_type}")
        
        if classification:
            details = classification.get("details", {})
            context_parts.append(f"Total Files: {details.get('total_files', 0)}")
            context_parts.append(f"Code Files: {details.get('code_files', 0)}")
            context_parts.append(f"Document Files: {details.get('document_files', 0)}")
            
            if details.get("project_type"):
                context_parts.append(f"Project Type: {details['project_type']}")
            
            code_structure = details.get("code_structure", {})
            if code_structure.get("primary_languages"):
                langs = ", ".join(code_structure["primary_languages"])
                context_parts.append(f"Primary Languages: {langs}")
        
        # CRITICAL: Include actual file contents
        context_parts.append("\n=== ACTUAL FILES IN PROJECT ===\n")
        
        # Show actual code files with content
        code_files = [f for f in file_index if f.get('type') == 'code']
        
        if code_files:
            context_parts.append(f"Found {len(code_files)} code files:\n")
            
            # Include content from up to 5 files
            for idx, file_info in enumerate(code_files[:5], 1):
                file_path = file_info.get('relative_path', 'unknown')
                content = file_info.get('content', '')
                
                if content:
                    # Limit content to first 500 chars per file to avoid token limits
                    content_preview = content[:500] if len(content) > 500 else content
                    context_parts.append(f"\n--- File {idx}: {file_path} ---")
                    context_parts.append(content_preview)
                    if len(content) > 500:
                        context_parts.append(f"... (truncated, total {len(content)} chars)")
                else:
                    context_parts.append(f"\n--- File {idx}: {file_path} (no content) ---")
        
        # Code analysis for code-related queries
        if query_type == "code_related" and code_analysis:
            total_issues = code_analysis.get("total_issues", {})
            context_parts.append(f"\n=== CODE ANALYSIS RESULTS ===")
            context_parts.append(f"- Errors: {total_issues.get('errors', 0)}")
            context_parts.append(f"- Warnings: {total_issues.get('warnings', 0)}")
            context_parts.append(f"- Suggestions: {total_issues.get('info', 0)}")
            
            # Add specific issues
            file_results = code_analysis.get("file_results", [])
            if file_results:
                context_parts.append("\nIssues Found:")
                for result in file_results[:5]:  # Top 5 files
                    if result.get("issues"):
                        context_parts.append(f"\n{result['file_path']}:")
                        for issue in result["issues"][:3]:  # Top 3 issues per file
                            context_parts.append(f"  - Line {issue.get('line_number')}: {issue.get('message')}")
        
        # File list for general queries
        if query_type in ["general", "document_related"]:
            context_parts.append(f"\n=== FILE LIST ===")
            
            # List all files with their names
            for file_info in file_index[:10]:  # Show first 10 files
                file_path = file_info.get('relative_path', 'unknown')
                file_type = file_info.get('type', 'unknown')
                size = file_info.get('size_bytes', 0)
                context_parts.append(f"- {file_path} ({file_type}, {size} bytes)")
        
        return "\n".join(context_parts)
    
    def _generate_suggestions(self, code_analysis: Dict) -> list:
        """Generate actionable suggestions from code analysis."""
        suggestions = []
        
        total_issues = code_analysis.get("total_issues", {})
        
        if total_issues.get("errors", 0) > 0:
            suggestions.append("Fix syntax errors before running the code")
        
        if total_issues.get("warnings", 0) > 5:
            suggestions.append("Review and address code quality warnings")
        
        file_results = code_analysis.get("file_results", [])
        for result in file_results:
            for issue in result.get("issues", []):
                if issue.get("suggestion"):
                    suggestions.append(issue["suggestion"])
        
        # Limit to top 5 unique suggestions
        return list(set(suggestions))[:5]


class FolderAnalyzerGraph:
    """LangGraph-based folder analyzer system."""
    
    def __init__(self, llm):
        """Initialize the graph."""
        self.llm = llm
        self.graph_builder = StateGraph(FolderAnalysisState)
        self.analyzer_node = FolderAnalyzerNode(llm)
    
    def build(self):
        """Build the graph."""
        # Add nodes
        self.graph_builder.add_node("scan_folder", self.analyzer_node.scan_folder)
        self.graph_builder.add_node("classify_content", self.analyzer_node.classify_content)
        self.graph_builder.add_node("analyze_code", self.analyzer_node.analyze_code)
        self.graph_builder.add_node("analyze_dependencies", self.analyzer_node.analyze_dependencies)  # NEW
        self.graph_builder.add_node("scan_security", self.analyzer_node.scan_security)  # NEW
        self.graph_builder.add_node("generate_fixes", self.analyzer_node.generate_fixes)  # NEW
        self.graph_builder.add_node("route_query", self.analyzer_node.route_query)
        self.graph_builder.add_node("answer_query", self.analyzer_node.answer_query)
        
        # Add edges - sequential workflow
        self.graph_builder.add_edge(START, "scan_folder")
        self.graph_builder.add_edge("scan_folder", "classify_content")
        self.graph_builder.add_edge("classify_content", "analyze_code")
        self.graph_builder.add_edge("analyze_code", "analyze_dependencies")  # NEW
        self.graph_builder.add_edge("analyze_dependencies", "scan_security")  # NEW
        self.graph_builder.add_edge("scan_security", "generate_fixes")  # NEW
        self.graph_builder.add_edge("generate_fixes", "route_query")
        self.graph_builder.add_edge("route_query", "answer_query")
        self.graph_builder.add_edge("answer_query", END)
        
        return self.graph_builder.compile()


def create_folder_analyzer_graph(llm):
    """Create and return compiled folder analyzer graph."""
    graph_builder = FolderAnalyzerGraph(llm)
    return graph_builder.build()
