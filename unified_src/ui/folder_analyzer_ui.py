"""
UI component for Folder & Codebase Analysis.
This is an ADD-ONLY module that doesn't affect existing functionality.
"""
import streamlit as st
import os
from unified_src.services.llm_service import get_llm
from unified_src.agents.folder_analyzer import create_folder_analyzer_graph
from unified_src.utils.helpers import (
    initialize_session_state, get_module_state, update_module_state,
    display_error, display_success, display_info
)
import logging

logger = logging.getLogger(__name__)


def render_folder_analyzer_ui():
    """Render the folder & codebase analysis interface."""
    st.header("📁 Folder & Codebase Analysis")
    st.write("Analyze folders, detect project types, find code issues, and get intelligent answers about your codebase.")
    
    initialize_session_state()
    
    # Get or initialize folder analyzer state
    folder_state = get_module_state("folder_analyzer")
    
    # Sidebar controls
    with st.sidebar:
        st.subheader("Folder Analysis Settings")
        
        recursive_scan = st.checkbox("Scan subdirectories", value=True, key="recursive_scan")
        
        st.divider()
        
        if st.button("🗑️ Clear Analysis", use_container_width=True):
            folder_state.clear()
            update_module_state("folder_analyzer", folder_state)
            display_success("Analysis cleared!")
            st.rerun()
    
    # Main content
    st.subheader("📂 Select Folder to Analyze")
    
    col1, col2 = st.columns([3, 1])
    
    with col1:
        folder_path = st.text_input(
            "Folder Path",
            placeholder="e.g., C:\\Users\\YourName\\Projects\\my-project",
            help="Enter the full path to the folder you want to analyze",
            key="folder_path_input"
        )
    
    with col2:
        st.write("")  # Spacing
        st.write("")  # Spacing
        scan_button = st.button("🔍 Scan Folder", use_container_width=True, type="primary")
    
    # Scan folder
    if scan_button:
        if not folder_path:
            display_error("Please enter a folder path!")
            return
        
        if not os.path.exists(folder_path):
            display_error(f"Folder not found: {folder_path}")
            return
        
        if not os.path.isdir(folder_path):
            display_error(f"Path is not a directory: {folder_path}")
            return
        
        try:
            llm = get_llm()
            graph = create_folder_analyzer_graph(llm)
            
            with st.spinner("🔄 Scanning and analyzing folder... This may take a moment."):
                state = {
                    "folder_path": folder_path,
                    "file_index": None,
                    "scan_stats": None,
                    "content_type": None,
                    "classification": None,
                    "code_analysis": None,
                    "dependency_analysis": None,  # NEW
                    "security_scan": None,  # NEW
                    "generated_fixes": None,  # NEW
                    "user_query": None,
                    "query_type": None,
                    "answer": None,
                    "suggestions": None,
                    "error": None
                }
                
                result = graph.invoke(state)
            
            if result.get("error"):
                display_error(result["error"])
                return
            
            # Save to session state
            folder_state["analysis_result"] = result
            folder_state["folder_path"] = folder_path
            update_module_state("folder_analyzer", folder_state)
            
            display_success(f"✅ Scanned {result['scan_stats']['total_files']} files successfully!")
            st.rerun()
        
        except Exception as e:
            display_error(f"Failed to analyze folder: {str(e)}")
            logger.exception("Folder analysis error")
    
    # Display results if available
    if "analysis_result" in folder_state:
        result = folder_state["analysis_result"]
        
        st.divider()
        st.subheader("📊 Analysis Results")
        
        # Display statistics
        stats = result.get("scan_stats", {})
        classification = result.get("classification", {})
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Files", stats.get("total_files", 0))
        with col2:
            st.metric("Code Files", stats.get("code_files", 0))
        with col3:
            st.metric("Documents", stats.get("document_files", 0))
        with col4:
            size_mb = stats.get("total_size_bytes", 0) / (1024 * 1024)
            st.metric("Total Size", f"{size_mb:.2f} MB")
        
        # Display classification
        st.divider()
        content_type = result.get("content_type", "unknown")
        
        if content_type == "codebase":
            st.success("✅ **Detected as:** Codebase")
        elif content_type == "documents":
            st.info("📄 **Detected as:** Document Collection")
        elif content_type == "hybrid":
            st.warning("🔀 **Detected as:** Hybrid (Code + Documents)")
        else:
            st.error("❓ **Detected as:** Unknown")
        
        # Display project details
        if classification:
            details = classification.get("details", {})
            
            col1, col2 = st.columns(2)
            
            with col1:
                if details.get("project_type"):
                    st.info(f"🎯 **Project Type:** {details['project_type']}")
                
                code_structure = details.get("code_structure", {})
                if code_structure.get("primary_languages"):
                    langs = ", ".join(code_structure["primary_languages"])
                    st.info(f"💻 **Primary Languages:** {langs}")
            
            with col2:
                if code_structure.get("config_files"):
                    st.info(f"⚙️ **Config Files:** {', '.join(code_structure['config_files'][:3])}")
                
                if code_structure.get("has_tests"):
                    st.success("✅ **Has Tests:** Yes")
        
        # Display code analysis if available
        code_analysis = result.get("code_analysis")
        if code_analysis and not code_analysis.get("error"):
            st.divider()
            st.subheader("🔍 Code Analysis")
            
            total_issues = code_analysis.get("total_issues", {})
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                error_count = total_issues.get("errors", 0)
                st.metric("Errors", error_count, delta=None if error_count == 0 else "Fix Required")
            with col2:
                warning_count = total_issues.get("warnings", 0)
                st.metric("Warnings", warning_count)
            with col3:
                info_count = total_issues.get("info", 0)
                st.metric("Suggestions", info_count)
            
            # Display file-level issues
            file_results = code_analysis.get("file_results", [])
            if file_results:
                with st.expander(f"📄 View Issues ({len(file_results)} files analyzed)", expanded=False):
                    for file_result in file_results:
                        if file_result.get("issues"):
                            st.markdown(f"**{file_result['file_path']}**")
                            
                            for issue in file_result["issues"]:
                                severity = issue.get("severity", "info")
                                line_num = issue.get("line_number", "?")
                                message = issue.get("message", "")
                                suggestion = issue.get("suggestion")
                                
                                if severity == "error":
                                    st.error(f"❌ Line {line_num}: {message}")
                                elif severity == "warning":
                                    st.warning(f"⚠️ Line {line_num}: {message}")
                                else:
                                    st.info(f"💡 Line {line_num}: {message}")
                                
                                if suggestion:
                                    st.caption(f"   💡 Suggestion: {suggestion}")
                            
                            st.divider()
        
        # Interactive Q&A
        st.divider()
        st.subheader("💬 Ask Questions About This Folder")
        
        example_questions = {
            "Code-related": [
                "What errors did you find?",
                "How can I fix the import issues?",
                "What code quality improvements do you suggest?"
            ],
            "General": [
                "What is this project about?",
                "Explain the folder structure",
                "What are the main components?"
            ]
        }
        
        with st.expander("💡 Example Questions"):
            for category, questions in example_questions.items():
                st.markdown(f"**{category}:**")
                for q in questions:
                    st.markdown(f"- {q}")
        
        user_query = st.text_input(
            "Your Question",
            placeholder="e.g., What errors did you find in my code?",
            key="user_query_input"
        )
        
        if st.button("🤔 Ask", use_container_width=True):
            if not user_query:
                display_error("Please enter a question!")
                return
            
            try:
                llm = get_llm()
                graph = create_folder_analyzer_graph(llm)
                
                with st.spinner("🔄 Analyzing your question..."):
                    # Update state with query
                    query_state = result.copy()
                    query_state["user_query"] = user_query
                    
                    # Run only the query-related nodes
                    answer_result = graph.invoke(query_state)
                
                if answer_result.get("error"):
                    display_error(answer_result["error"])
                    return
                
                # Display answer
                st.divider()
                st.subheader("💡 Answer")
                st.write(answer_result.get("answer", "No answer generated"))
                
                # Display suggestions if available
                suggestions = answer_result.get("suggestions")
                if suggestions:
                    st.divider()
                    st.subheader("🎯 Suggestions")
                    for i, suggestion in enumerate(suggestions, 1):
                        st.info(f"{i}. {suggestion}")
            
            except Exception as e:
                display_error(f"Failed to answer question: {str(e)}")
                logger.exception("Q&A error")
    
    # Tips section
    with st.expander("💡 Tips for Better Analysis"):
        st.markdown("""
        - **Code Projects**: Works best with Python, JavaScript, TypeScript projects
        - **Project Size**: Optimized for projects up to 1000 files
        - **Ask Specific Questions**: Be specific about what you want to know
        - **Code Issues**: Ask about errors, warnings, or improvement suggestions
        - **Structure**: Ask about project organization and architecture
        """)
