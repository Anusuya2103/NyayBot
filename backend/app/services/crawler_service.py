import aiohttp
import hashlib
from typing import Optional, Dict, Any, Set, List
from bs4 import BeautifulSoup
import re
from urllib.parse import urlparse, urljoin, quote
import logging
from datetime import datetime, timezone, timedelta
import random

from app.config.config import get_settings

logger = logging.getLogger(__name__)

class CrawlerService:
    """Service for crawling and extracting content from websites"""
    
    def __init__(self):
        self.settings = get_settings()
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ]
        self.timeout = 30
        self.max_content_length = 10000
        self.allowed_domains = [
            "gov.in",
            "nic.in",
            "india.gov.in",
            "consumer.gov.in",
            "labour.gov.in",
            "rti.gov.in",
            "tngov.in",
            "tn.gov.in"
        ]
        
        # Search engines for fallback
        self.search_urls = [
            "https://www.google.com/search?q=",
            "https://www.bing.com/search?q=",
            "https://duckduckgo.com/html/?q="
        ]
    
    async def crawl_page(self, url: str) -> Optional[Dict[str, Any]]:
        """Crawl a web page and extract content with better handling"""
        
        if not self._is_allowed_domain(url):
            logger.warning(f"Domain not allowed: {url}")
            return None
        
        try:
            # Use a random user agent
            user_agent = random.choice(self.user_agents)
            
            # Create a session with proper headers
            connector = aiohttp.TCPConnector(ssl=False)  # Disable SSL verification for gov sites
            
            async with aiohttp.ClientSession(connector=connector) as session:
                headers = {
                    "User-Agent": user_agent,
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.5",
                    "Accept-Encoding": "gzip, deflate",
                    "Connection": "keep-alive",
                    "Upgrade-Insecure-Requests": "1",
                    "Cache-Control": "max-age=0"
                }
                
                async with session.get(
                    url,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                    ssl=False  # Disable SSL verification
                ) as response:
                    
                    if response.status == 403:
                        logger.warning(f"Access forbidden (403) for {url}, trying with different headers")
                        # Try with a different user agent
                        headers["User-Agent"] = random.choice(self.user_agents)
                        async with session.get(url, headers=headers, timeout=30, ssl=False) as retry_response:
                            if retry_response.status != 200:
                                logger.warning(f"Failed to crawl {url}: {retry_response.status}")
                                return None
                            html = await retry_response.text()
                    elif response.status != 200:
                        logger.warning(f"Failed to crawl {url}: {response.status}")
                        return None
                    else:
                        html = await response.text()
                    
                    content = self._extract_content(html, url)
                    
                    if not content:
                        logger.warning(f"No content extracted from {url}")
                        return None
                    
                    return {
                        "url": url,
                        "title": self._extract_title(html),
                        "content": content,
                        "content_hash": hashlib.sha256(content.encode()).hexdigest(),
                        "content_type": response.headers.get("content-type", "text/html"),
                        "last_crawled_at": datetime.now(timezone.utc),
                        "domain": urlparse(url).netloc
                    }
                    
        except aiohttp.ClientError as e:
            logger.error(f"Client error crawling {url}: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Error crawling {url}: {str(e)}")
            return None
    
    async def search_and_crawl(self, query: str, max_results: int = 3) -> List[Dict[str, Any]]:
        """Search the internet and crawl relevant pages"""
        
        results = []
        
        # Try official government search first
        official_results = await self._search_official_sites(query)
        results.extend(official_results)
        
        # If not enough results, try Google search
        if len(results) < max_results:
            search_results = await self._search_google(query, max_results - len(results))
            results.extend(search_results)
        
        # Crawl each URL
        crawled_results = []
        for url_info in results[:max_results]:
            url = url_info.get("url")
            if url:
                page_data = await self.crawl_page(url)
                if page_data:
                    # Extract relevant info based on query
                    relevant_content = await self.extract_relevant_info(
                        page_data["content"],
                        query
                    )
                    if relevant_content:
                        page_data["content"] = relevant_content
                        page_data["source"] = url_info.get("source", "web")
                        crawled_results.append(page_data)
        
        return crawled_results
    
    async def _search_official_sites(self, query: str) -> List[Dict[str, str]]:
        """Search official government websites"""
        
        results = []
        query_encoded = quote(query)
        
        official_sites = [
            {"name": "India.gov.in", "url": f"https://www.india.gov.in/search/site?query={query_encoded}"},
            {"name": "Consumer Affairs", "url": f"https://consumeraffairs.nic.in/?s={query_encoded}"},
            {"name": "Labour Ministry", "url": f"https://labour.gov.in/?s={query_encoded}"},
        ]
        
        for site in official_sites:
            results.append({
                "url": site["url"],
                "source": site["name"]
            })
        
        return results
    
    async def _search_google(self, query: str, max_results: int) -> List[Dict[str, str]]:
        """Search Google for legal information"""
        
        results = []
        search_terms = [
            f"{query} site:gov.in",
            f"{query} India law",
            f"{query} legal procedure",
            f"{query} act section"
        ]
        
        # Use a simple approach - try to generate URLs for known legal sites
        # In production, you'd use a proper search API or web scraping
        query_encoded = quote(query)
        
        # Known legal resource URLs
        legal_resources = [
            f"https://www.indiacode.nic.in/handle/123456789/1362?search={query_encoded}",
            f"https://www.prsindia.org/search?query={query_encoded}",
            f"https://legalaffairs.gov.in/search?q={query_encoded}"
        ]
        
        for url in legal_resources[:max_results]:
            results.append({
                "url": url,
                "source": "legal_resource"
            })
        
        return results
    
    def _is_allowed_domain(self, url: str) -> bool:
        """Check if domain is allowed for crawling"""
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        
        for allowed in self.allowed_domains:
            if allowed.startswith(".") and domain.endswith(allowed):
                return True
            if domain == allowed or domain.endswith(f".{allowed}"):
                return True
        
        return False
    
    def _extract_title(self, html: str) -> Optional[str]:
        """Extract page title"""
        try:
            soup = BeautifulSoup(html, 'html.parser')
            title_tag = soup.find('title')
            if title_tag:
                return title_tag.get_text().strip()
        except:
            pass
        return None
    
    def _extract_content(self, html: str, url: str) -> str:
        """Extract meaningful content from HTML"""
        try:
            soup = BeautifulSoup(html, 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style", "nav", "header", "footer", "aside"]):
                script.decompose()
            
            # Try to find main content areas
            content_selectors = [
                'main', '#main', '.main-content', '.content',
                'article', '.article', '.post-content',
                '.page-content', '#content', '.entry-content'
            ]
            
            # Try each selector
            for selector in content_selectors:
                element = soup.select_one(selector)
                if element:
                    text = element.get_text(separator=' ', strip=True)
                    text = re.sub(r'\s+', ' ', text)
                    if len(text) > 500:
                        return text[:self.max_content_length]
            
            # If no main content found, use body text
            body = soup.find('body')
            if body:
                text = body.get_text(separator=' ', strip=True)
                text = re.sub(r'\s+', ' ', text)
                return text[:self.max_content_length]
            
            # Fallback to all text
            text = soup.get_text(separator=' ', strip=True)
            text = re.sub(r'\s+', ' ', text)
            return text[:self.max_content_length]
            
        except Exception as e:
            logger.error(f"Error extracting content: {str(e)}")
            return ""
    
    async def extract_relevant_info(self, content: str, query: str) -> str:
        """Extract information relevant to query"""
        
        # Split into sentences
        sentences = re.split(r'[.!?]+', content)
        sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
        
        # Score sentences based on query terms
        query_terms = set(query.lower().split())
        scored_sentences = []
        
        for sentence in sentences:
            sentence_lower = sentence.lower()
            score = sum(1 for term in query_terms if term in sentence_lower)
            if score > 0:
                scored_sentences.append((score, sentence))
        
        # Sort by relevance and return top sentences
        scored_sentences.sort(key=lambda x: x[0], reverse=True)
        relevant = [s for _, s in scored_sentences[:10]]
        
        if relevant:
            return '\n\n'.join(relevant)
        else:
            # Return first few sentences as fallback
            return '\n\n'.join(sentences[:3])