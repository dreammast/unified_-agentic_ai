"""
Research Q&A Agent - Answer questions based on provided URLs.
Performs retrieval and grounded answer generation.
"""
from langgraph.graph import StateGraph, START, END
from typing import Dict, Any, List
import logging
from unified_src.services.llm_service import get_llm
from unified_src.services.states import ResearchQAState, Citation
from unified_src.services.web_loader import WebLoader
from unified_src.services.citation_engine import CitationEngine

logger = logging.getLogger(__name__)


class ResearchQANode:
    """Node for research Q&A processing."""
    
    def __init__(self, llm):
        self.llm = llm
        self.web_loader = WebLoader()
        self.citation_engine = CitationEngine()
    
    def load_urls(self, state: ResearchQAState) -> Dict[str, Any]:
        """Load content from provided URLs."""
        urls = state.get("urls", [])
        
        if not urls:
            state["error"] = "No URLs provided"
            return state
        
        logger.info(f"Loading {len(urls)} URLs for Q&A")
        
        try:
            result = self.web_loader.load_urls(urls)
            chunks = result.get("chunks", [])
            urls_processed = result.get("urls_processed", 0)
            
            if not chunks or urls_processed == 0:
                state["error"] = f"Failed to extract content from the provided URLs. Please check if the URLs are accessible and contain readable content."
                state["chunks"] = []
                return state
            
            state["chunks"] = chunks
            logger.info(f"Successfully loaded {urls_processed} URLs with {len(chunks)} chunks")
            return state
        except Exception as e:
            logger.error(f"Error loading URLs: {str(e)}")
            state["error"] = f"Failed to load URLs: {str(e)}"
            state["chunks"] = []
            return state
    
    def chunk_content(self, state: ResearchQAState) -> Dict[str, Any]:
        """Content already chunked in load_urls, but this node validates chunks."""
        if not state.get("chunks"):
            state["error"] = "No content chunks available"
            return state
        
        logger.info(f"Processed {len(state['chunks'])} content chunks")
        return state
    
    def retrieve_relevant_info(self, state: ResearchQAState) -> Dict[str, Any]:
        """Retrieve relevant information for the question."""
        question = state.get("question", "")
        chunks = state.get("chunks", [])
        
        if not question or not chunks:
            state["error"] = "Question or chunks missing"
            return state
        
        logger.info(f"Retrieving information for question: {question}")
        logger.info(f"Total chunks available: {len(chunks)}")
        
        try:
            # Improved relevance scoring with multiple strategies
            question_lower = question.lower()
            question_words = set(word for word in question_lower.split() if len(word) > 2)  # Filter short words
            
            scored_chunks = []
            for chunk in chunks:
                content = chunk.get("content", "")
                if not content or len(content.strip()) < 20:
                    continue
                    
                content_lower = content.lower()
                
                # Strategy 1: Exact word matching
                exact_matches = sum(1 for word in question_words if word in content_lower)
                
                # Strategy 2: Substring matching (for phrases)
                substring_score = 1.0 if any(word in content_lower for word in question_words) else 0.0
                
                # Strategy 3: Question phrase in content
                phrase_score = 2.0 if question_lower in content_lower else 0.0
                
                # Combined score
                total_score = (exact_matches * 1.0) + substring_score + phrase_score
                
                scored_chunks.append({
                    "chunk": chunk,
                    "score": total_score,
                    "content_length": len(content)
                })
            
            # Sort by relevance score, then by content length
            scored_chunks.sort(key=lambda x: (x["score"], x["content_length"]), reverse=True)
            
            # Take top 10 chunks (increased from 5 for better context)
            # If no chunks have a good score, still take the top 5 by length
            if scored_chunks:
                if scored_chunks[0]["score"] > 0:
                    # We have relevant chunks
                    top_chunks = scored_chunks[:10]
                    logger.info(f"Found {len(top_chunks)} relevant chunks with scores")
                else:
                    # No keyword matches, but take top chunks by length anyway
                    top_chunks = scored_chunks[:5]
                    logger.warning(f"No keyword matches found, using top {len(top_chunks)} chunks by length")
                
                state["retrieved_chunks"] = [item["chunk"] for item in top_chunks]
                
                # Add citations from retrieved chunks
                for item in top_chunks:
                    chunk = item["chunk"]
                    metadata = chunk.get("metadata", {})
                    
                    self.citation_engine.add_citation(
                        title=metadata.get("title", "Unknown"),
                        url=metadata.get("url", ""),
                        excerpt=chunk.get("content", "")[:200]
                    )
                
                logger.info(f"Retrieved {len(state['retrieved_chunks'])} chunks for answering")
            else:
                logger.warning("No valid chunks found after filtering")
                state["retrieved_chunks"] = []
            
            return state
        except Exception as e:
            logger.error(f"Error retrieving information: {str(e)}")
            state["error"] = f"Retrieval failed: {str(e)}"
            return state
    
    def answer_question(self, state: ResearchQAState) -> Dict[str, Any]:
        """Generate answer based on retrieved information."""
        question = state.get("question", "")
        chunks = state.get("retrieved_chunks", [])
        
        if not chunks:
            state["answer"] = "I couldn't find relevant information in the provided URLs to answer your question. The URLs may not contain content related to your query, or the content may not have been successfully extracted."
            logger.warning("No relevant chunks found for answering")
            return state
        
        logger.info(f"Generating answer from {len(chunks)} chunks")
        
        try:
            # Build context from relevant chunks
            context_parts = []
            skipped_chunks = 0
            
            for idx, chunk in enumerate(chunks):
                content = chunk.get("content", "")
                
                # More lenient content check
                if not content or len(content.strip()) < 5:
                    skipped_chunks += 1
                    logger.debug(f"Skipped chunk {idx} - too short ({len(content)} chars)")
                    continue
                    
                metadata = chunk.get("metadata", {})
                source = metadata.get("title", "Unknown Source")
                url = metadata.get("url", "")
                
                # Include source info in context
                context_parts.append(f"[Source: {source}]\n[URL: {url}]\n{content}")
                logger.debug(f"Added chunk {idx} from {source} ({len(content)} chars)")
            
            logger.info(f"Built context from {len(context_parts)} chunks (skipped {skipped_chunks})")
            
            if not context_parts:
                state["answer"] = "The URLs were loaded but the extracted content was too short or empty. Please try different URLs with more substantial content."
                logger.warning("All chunks were too short after filtering")
                return state
            
            context = "\n\n---\n\n".join(context_parts)
            
            # Log context length for debugging
            logger.info(f"Total context length: {len(context)} characters")
            
            prompt = f"""Based on the following context from the provided URLs, answer the user's question. 
Be specific and cite the sources where you found the information.

Context from URLs:
{context}

Question: {question}

Instructions:
1. Provide a detailed answer based on the context above
2. Reference the specific sources you used
3. If the context doesn't fully answer the question, acknowledge that and provide what information is available
4. Be helpful and informative even if the match isn't perfect"""
            
            response = self.llm.invoke(prompt)
            state["answer"] = response.content
            
            logger.info("Answer generated successfully")
            return state
        except Exception as e:
            logger.error(f"Error generating answer: {str(e)}")
            state["error"] = f"Failed to generate answer: {str(e)}"
            return state
    
    def generate_citations(self, state: ResearchQAState) -> Dict[str, Any]:
        """Generate citations for the answer."""
        logger.info("Generating citations")
        
        try:
            citations = self.citation_engine.get_citations_list()
            state["citations"] = [
                Citation(
                    index=c["index"],
                    title=c["title"],
                    url=c["url"],
                    excerpt=c["excerpt"],
                    accessed_date=c.get("accessed_date")
                )
                for c in citations
            ]
            
            return state
        except Exception as e:
            logger.error(f"Error generating citations: {str(e)}")
            return state


class ResearchQAGraph:
    """LangGraph-based research Q&A system."""
    
    def __init__(self, llm):
        self.llm = llm
        self.graph_builder = StateGraph(ResearchQAState)
        self.qa_node = ResearchQANode(llm)
    
    def build(self):
        """Build the graph."""
        self.graph_builder.add_node("load_urls", self.qa_node.load_urls)
        self.graph_builder.add_node("chunk_content", self.qa_node.chunk_content)
        self.graph_builder.add_node("retrieve_relevant_info", self.qa_node.retrieve_relevant_info)
        self.graph_builder.add_node("answer_question", self.qa_node.answer_question)
        self.graph_builder.add_node("generate_citations", self.qa_node.generate_citations)
        
        self.graph_builder.add_edge(START, "load_urls")
        self.graph_builder.add_edge("load_urls", "chunk_content")
        self.graph_builder.add_edge("chunk_content", "retrieve_relevant_info")
        self.graph_builder.add_edge("retrieve_relevant_info", "answer_question")
        self.graph_builder.add_edge("answer_question", "generate_citations")
        self.graph_builder.add_edge("generate_citations", END)
        
        return self.graph_builder.compile()


def create_research_qa_graph(llm):
    """Create and return compiled research Q&A graph."""
    graph_builder = ResearchQAGraph(llm)
    return graph_builder.build()
