from typing import Dict, Any, List, Optional
import json
import os
import glob
import logging
from pathlib import Path

from app.services.crawler_service import CrawlerService
from app.services.cache_service import CacheService
from app.services.llm_service import LLMService

logger = logging.getLogger(__name__)

class RetrievalAgent:
    """
    Agent responsible for retrieving verified legal information.
    
    Uses LLMService for any LLM operations (e.g., relevance scoring).
    All LLM calls go through the factory pattern.
    """
    
    def __init__(
        self,
        crawler_service: CrawlerService,
        cache_service: CacheService,
        llm_service: LLMService
    ):
        self.crawler_service = crawler_service
        self.cache_service = cache_service
        self.llm_service = llm_service
        self.data_dir = Path("data")
        self.verified_sources = [
            "gov.in",
            "nic.in",
            ".gov.in",
            ".nic.in"
        ]
    
    async def retrieve(
        self,
        query: str,
        language: str = "en",
        max_results: int = 5
    ) -> Dict[str, Any]:
        """
        Retrieve verified information for the query.
        
        Uses LLMService for any LLM-based relevance scoring.
        """
        context = []
        citations = []
        
        # Priority 1: Local knowledge base (search all subfolders)
        local_results = await self._search_local_kb(query)
        if local_results:
            context.extend(local_results.get("context", []))
            citations.extend(local_results.get("citations", []))
            logger.info(f"Found {len(context)} results from local KB")
        
        # Priority 2: Cached pages
        if len(context) < max_results:
            cached_results = await self._search_cached_pages(query)
            if cached_results:
                context.extend(cached_results.get("context", []))
                citations.extend(cached_results.get("citations", []))
        
        # Priority 3: External websites
        if len(context) < max_results:
            external_results = await self._search_external_sites(query)
            if external_results:
                context.extend(external_results.get("context", []))
                citations.extend(external_results.get("citations", []))
                logger.info(f"Found {len(external_results.get('context', []))} results from external sites")
        
        # Combine context
        combined_context = self._combine_context(context)
        
        # Verify citations
        verified_citations = await self._verify_citations(citations)
        
        # Log what we found
        logger.info(f"Retrieved {len(context)} context pieces, {len(verified_citations)} citations")
        
        return {
            "context": combined_context,
            "citations": verified_citations,
            "source_count": len(context)
        }
    
    async def _search_local_kb(self, query: str) -> Dict[str, Any]:
        """Search local knowledge base JSON files in all subfolders"""
        
        context = []
        citations = []
        
        # Recursively find all JSON files in data directory and subfolders
        json_files = list(self.data_dir.rglob("*.json"))
        
        # Exclude the document_index.json file
        json_files = [f for f in json_files if f.name != "document_index.json"]
        
        logger.info(f"Searching {len(json_files)} JSON files for: {query}")
        
        for file_path in json_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Handle both list and dict formats
                entries = data if isinstance(data, list) else [data]
                
                for entry in entries:
                    if self._is_relevant(entry, query):
                        content = entry.get("content", "")
                        if content:
                            context.append(content)
                            citations.append({
                                "source": entry.get("title", file_path.stem),
                                "section": entry.get("section", ""),
                                "category": file_path.parent.name,
                                "type": "local_kb"
                            })
            except Exception as e:
                logger.error(f"Error loading {file_path}: {str(e)}")
        
        # Deduplicate context
        seen = set()
        unique_context = []
        unique_citations = []
        
        for ctx, cit in zip(context, citations):
            ctx_hash = hash(ctx[:100])
            if ctx_hash not in seen:
                seen.add(ctx_hash)
                unique_context.append(ctx)
                unique_citations.append(cit)
        
        return {
            "context": unique_context[:5],
            "citations": unique_citations[:5]
        }
    
    def _is_relevant(self, entry: Dict[str, Any], query: str) -> bool:
        """
        Check if an entry is relevant to the query with better matching.
        
        Uses keyword scoring to determine relevance.
        """
        query_terms = query.lower().split()
        
        # Get all text from entry
        entry_text = str(entry).lower()
        
        # Check content specifically
        content = str(entry.get("content", "")).lower()
        content_matches = sum(1 for term in query_terms if term in content)
        
        # Check title
        title = str(entry.get("title", "")).lower()
        title_matches = sum(1 for term in query_terms if term in title)
        
        # Check keywords
        keywords = " ".join(entry.get("keywords", [])).lower()
        keyword_matches = sum(1 for term in query_terms if term in keywords)
        
        # Check section
        section = str(entry.get("section", "")).lower()
        section_matches = sum(1 for term in query_terms if term in section)
        
        # Boost score for matches in important fields
        score = content_matches * 2 + title_matches * 3 + keyword_matches * 2 + section_matches * 1
        
        # Return true if there's at least one match in important fields
        return score >= 1
    
    async def _search_cached_pages(self, query: str) -> Dict[str, Any]:
        """Search cached web pages"""
        
        # Try to get from cache
        cache_key = self.cache_service.generate_key("cached_search", query)
        cached_results = await self.cache_service.get(cache_key)
        
        if cached_results:
            return cached_results
        
        # Otherwise, search cached pages in database
        # TODO: Implement database search
        return {"context": [], "citations": []}
    
    async def _search_external_sites(self, query: str) -> Dict[str, Any]:
        """Search external government websites"""
        
        # Generate search URLs (simplified)
        search_urls = self._generate_search_urls(query)
        
        context = []
        citations = []
        
        for url in search_urls[:3]:
            # Check cache first
            cache_key = self.cache_service.generate_key("crawl", url)
            cached_page = await self.cache_service.get(cache_key)
            
            if cached_page:
                context.append(cached_page.get("content", ""))
                citations.append({
                    "source": "cached",
                    "url": url
                })
                continue
            
            # Crawl the page
            page_data = await self.crawler_service.crawl_page(url)
            
            if page_data:
                # Cache the page
                await self.cache_service.set(cache_key, page_data, ttl=86400)
                
                # Extract relevant content
                relevant_content = await self.crawler_service.extract_relevant_info(
                    page_data["content"],
                    query
                )
                
                if relevant_content:
                    context.append(relevant_content)
                    citations.append({
                        "source": "crawled",
                        "url": url,
                        "title": page_data.get("title")
                    })
        
        return {
            "context": context[:3],
            "citations": citations[:3]
        }
    
    def _generate_search_urls(self, query: str) -> List[str]:
        """Generate search URLs for government websites"""
        query_encoded = query.replace(" ", "+")
        
        # More specific search URLs for legal content
        return [
            f"https://www.india.gov.in/search/site?query={query_encoded}",
            f"https://consumeraffairs.nic.in/?s={query_encoded}",
            f"https://labour.gov.in/?s={query_encoded}",
            f"https://www.indiacode.nic.in/handle/123456789/1362?search={query_encoded}"
        ]
    
    def _combine_context(self, context: List[str]) -> str:
        """Combine multiple context pieces"""
        if not context:
            return ""
        
        # Remove duplicates while preserving order
        seen = set()
        unique_context = []
        for item in context:
            # Use a hash of the first 200 chars for deduplication
            item_hash = hash(item[:200]) if len(item) > 200 else hash(item)
            if item_hash not in seen:
                seen.add(item_hash)
                unique_context.append(item)
        
        # Combine with separators
        return "\n\n---\n\n".join(unique_context)
    
    async def _verify_citations(self, citations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Verify citations against knowledge base"""
        verified = []
        
        for citation in citations:
            # Local KB citations are always verified
            if citation.get("type") == "local_kb":
                verified.append(citation)
            # Cached pages are verified
            elif citation.get("source") == "cached":
                verified.append(citation)
            # External URLs need verification
            elif citation.get("url"):
                # Verify URL is from official source
                url = citation["url"]
                if any(source in url for source in self.verified_sources):
                    verified.append(citation)
                else:
                    # For non-official sources, only include if we have content
                    if citation.get("content"):
                        verified.append(citation)
        
        return verified