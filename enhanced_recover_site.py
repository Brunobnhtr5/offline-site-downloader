#!/usr/bin/env python3
"""
enhanced_recover_site.py - Enhanced website recovery tool with anti-detection and comprehensive capture

This is an enhanced version of recover_site.py with the following improvements:
- Anti-detection techniques (rotating user agents, random delays)
- Comprehensive resource capture (JavaScript-loaded content, CSS imports, Service Workers)
- Intelligent retry strategies with multiple fallback methods
- Better error handling and progress tracking
- Configurable crawling behavior

Usage:
    python enhanced_recover_site.py [options] <url>
    
Options:
    --out-dir DIR         Output directory (default: recovered_site)
    --force              Force redownload of existing files
    --max-depth N        Maximum crawl depth (default: 10)
    --workers N          Number of parallel workers (default: 4)
    --timeout N          Request timeout in seconds (default: 30)
    --checkpoint FILE    Checkpoint file to resume from
    --log FILE          Log file (default: recovery.log)
    --compress          Create ZIP archive of recovered site
    --anti-detection    Enable anti-detection features
    --capture-iframes   Capture content inside iframes
    --capture-service-workers Capture Service Worker files
    --random-delays     Add random delays between requests
    --user-agent FILE   Custom user agent file (one per line)
"""

import argparse
import asyncio
import json
import logging
import os
import random
import re
import sys
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse
import aiohttp
import aiofiles
import brotli

try:
    from playwright.async_api import async_playwright, Browser, Page, Response, Route
except ImportError:
    print("Playwright not installed. Please run:")
    print("  pip install playwright")
    print("  playwright install")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

@dataclass
class EnhancedRecoveryConfig:
    """Enhanced configuration for the recovery process"""
    url: str
    out_dir: Path
    force: bool = False
    max_depth: int = 10
    workers: int = 4
    timeout: int = 30
    checkpoint_file: Optional[Path] = None
    log_file: Optional[Path] = None
    compress: bool = False
    
    # Anti-detection features
    anti_detection: bool = False
    capture_iframes: bool = False
    capture_service_workers: bool = False
    random_delays: bool = False
    user_agent_file: Optional[Path] = None
    
    # Advanced filtering options
    ignore_extensions: Set[str] = field(default_factory=set)
    max_file_size: Optional[int] = None
    external_dir: str = '_external'
    skip_media: bool = False
    skip_fonts: bool = False
    organize_by_type: bool = False
    
    # Advanced capture options
    capture_blobs: bool = True
    capture_css_imports: bool = True
    capture_js_imports: bool = True
    max_concurrent_requests: int = 10
    
    def __post_init__(self):
        """Process and validate configuration after initialization"""
        # Convert string paths to Path objects
        self.out_dir = Path(self.out_dir)
        if self.checkpoint_file:
            self.checkpoint_file = Path(self.checkpoint_file)
        if self.log_file:
            self.log_file = Path(self.log_file)
        if self.user_agent_file:
            self.user_agent_file = Path(self.user_agent_file)
            
        # Initialize ignore_extensions if not set
        if self.ignore_extensions is None:
            self.ignore_extensions = set()
            
        # Add media extensions if skip_media is True
        if self.skip_media:
            self.ignore_extensions.update({
                '.mp4', '.webm', '.ogg', '.mov', '.avi', '.mkv',
                '.mp3', '.wav', '.m4a', '.aac'
            })
            
        # Add font extensions if skip_fonts is True
        if self.skip_fonts:
            self.ignore_extensions.update({
                '.woff', '.woff2', '.ttf', '.otf', '.eot'
            })
            
        # Convert ignore_extensions to lowercase
        self.ignore_extensions = {ext.lower() for ext in self.ignore_extensions}
    
    def should_download(self, url: str, size: Optional[int] = None) -> bool:
        """Check if a file should be downloaded based on config"""
        parsed = urlparse(url)
        ext = os.path.splitext(parsed.path)[1].lower()
        
        # Check extension
        if ext in self.ignore_extensions:
            return False
            
        # Check file size if provided and max_file_size is set
        if size and self.max_file_size and size > self.max_file_size:
            return False
            
        return True
        
    def get_save_path(self, url: str) -> Path:
        """Determine where to save a file based on its URL and configuration"""
        parsed = urlparse(url)
        base_domain = urlparse(self.url).netloc
        
        if parsed.netloc == base_domain:
            # File from main domain
            rel_path = parsed.path.lstrip('/')
        else:
            # File from external domain
            if self.external_dir:
                rel_path = f"{self.external_dir}/{parsed.netloc}/{parsed.path.lstrip('/')}"
            else:
                rel_path = f"{parsed.netloc}/{parsed.path.lstrip('/')}"
                
        # Normalize rel_path and ensure we always have a filename.
        # If the URL path ends with '/' or the last path segment has no extension,
        # treat it as a directory and append 'index.html' so we don't attempt to
        # write a file where a directory already exists (WinError 183 on Windows).
        rel_path = rel_path or ''
        # Strip any leading/trailing slashes for checks but preserve for join below
        stripped = rel_path.rstrip('/')
        last_segment = os.path.basename(stripped)
        _, last_ext = os.path.splitext(last_segment)
        
        # Check if this would create a file where a directory exists
        potential_path = self.out_dir / rel_path
        if potential_path.exists() and potential_path.is_dir():
            # If a directory exists at this path, append index.html
            if stripped:
                rel_path = f"{stripped}/index.html"
            else:
                rel_path = 'index.html'
        elif parsed.path.endswith('/') or last_segment == '' or last_ext == '':
            # Append index.html to directories or paths without extension
            if stripped:
                rel_path = f"{stripped}/index.html"
            else:
                rel_path = 'index.html'
                
        # Organize by file type if configured
        if self.organize_by_type:
            ext = os.path.splitext(parsed.path)[1].lower()
            if ext:
                file_type = {
                    '.js': 'js',
                    '.css': 'css',
                    '.png': 'img',
                    '.jpg': 'img',
                    '.jpeg': 'img',
                    '.gif': 'img',
                    '.svg': 'img',
                    '.woff': 'fonts',
                    '.woff2': 'fonts',
                    '.ttf': 'fonts',
                    '.mp4': 'media',
                    '.webm': 'media',
                    '.mp3': 'media',
                }.get(ext)
                
                if file_type:
                    rel_path = f"{file_type}/{rel_path}"
                    
        return self.out_dir / rel_path

class AntiDetectionManager:
    """Manages anti-detection features"""
    
    def __init__(self, config: EnhancedRecoveryConfig):
        self.config = config
        self.user_agents = self._load_user_agents()
        self.request_count = 0
        
    def _load_user_agents(self) -> List[str]:
        """Load user agents from file or use defaults"""
        if self.config.user_agent_file and self.config.user_agent_file.exists():
            try:
                with open(self.config.user_agent_file, 'r') as f:
                    return [line.strip() for line in f if line.strip()]
            except Exception as e:
                logging.warning(f"Failed to load user agents from file: {e}")
        
        # Default user agents
        return [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (X11; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/120.0.0.0 Safari/537.36'
        ]
    
    def get_random_user_agent(self) -> str:
        """Get a random user agent"""
        return random.choice(self.user_agents)
    
    def can_fetch(self, url: str) -> bool:
        """Robots.txt checks disabled — always allow fetching."""
        return True
    
    def get_delay(self) -> float:
        """Get random delay for anti-detection"""
        if not self.config.random_delays:
            return 0.0
        
        # Random delay between 0.5 and 3 seconds
        return random.uniform(0.5, 3.0)
    
    def get_headers(self, base_url: str) -> Dict[str, str]:
        """Get headers with anti-detection features"""
        headers = {
            'User-Agent': self.get_random_user_agent(),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Cache-Control': 'max-age=0'
        }
        
        # Add referer for same-origin requests
        parsed_base = urlparse(base_url)
        headers['Referer'] = f"{parsed_base.scheme}://{parsed_base.netloc}/"
        
        return headers

class ResourceCaptureManager:
    """Manages comprehensive resource capture"""
    
    def __init__(self, config: EnhancedRecoveryConfig, anti_detection: AntiDetectionManager):
        self.config = config
        self.anti_detection = anti_detection
        self.captured_resources: Set[str] = set()
        self.failed_resources: Set[str] = set()
        
    async def capture_css_imports(self, css_content: str, base_url: str) -> List[str]:
        """Extract URLs from CSS @import statements and url() functions"""
        urls = []
        
        # Find @import statements
        import_pattern = r'@import\s+(?:url\()?["\']?([^"\')\s]+)["\']?\)?'
        for match in re.finditer(import_pattern, css_content, re.IGNORECASE):
            url = urljoin(base_url, match.group(1))
            urls.append(url)
        
        # Find url() functions
        url_pattern = r'url\(["\']?([^"\')\s]+)["\']?\)'
        for match in re.finditer(url_pattern, css_content, re.IGNORECASE):
            url = urljoin(base_url, match.group(1))
            urls.append(url)
        
        return urls
    
    async def capture_js_imports(self, js_content: str, base_url: str) -> List[str]:
        """Extract URLs from JavaScript import statements and fetch calls"""
        urls = []
        
        # Find import statements
        import_pattern = r'import\s+.*?from\s+["\']([^"\']+)["\']'
        for match in re.finditer(import_pattern, js_content):
            url = urljoin(base_url, match.group(1))
            urls.append(url)
        
        # Find dynamic imports
        dynamic_import_pattern = r'import\(["\']([^"\']+)["\']\)'
        for match in re.finditer(dynamic_import_pattern, js_content):
            url = urljoin(base_url, match.group(1))
            urls.append(url)
        
        # Find fetch calls
        fetch_pattern = r'fetch\(["\']([^"\']+)["\']\)'
        for match in re.finditer(fetch_pattern, js_content):
            url = urljoin(base_url, match.group(1))
            urls.append(url)
        
        return urls
    
    async def capture_service_workers(self, page: Page) -> List[str]:
        """Capture Service Worker registrations"""
        if not self.config.capture_service_workers:
            return []
        
        try:
            sw_urls = await page.evaluate("""
                () => {
                    const swUrls = [];
                    if ('serviceWorker' in navigator) {
                        // Check for existing registrations
                        navigator.serviceWorker.getRegistrations().then(registrations => {
                            registrations.forEach(reg => {
                                if (reg.active) {
                                    swUrls.push(reg.active.scriptURL);
                                }
                            });
                        });
                    }
                    return swUrls;
                }
            """)
            return sw_urls
        except Exception as e:
            logging.warning(f"Failed to capture service workers: {e}")
            return []
    
    async def capture_iframe_content(self, page: Page) -> List[str]:
        """Capture content from iframes"""
        if not self.config.capture_iframes:
            return []
        
        urls = []
        try:
            iframes = await page.query_selector_all('iframe')
            for iframe in iframes:
                src = await iframe.get_attribute('src')
                if src:
                    urls.append(src)
        except Exception as e:
            logging.warning(f"Failed to capture iframe content: {e}")
        
        return urls

class EnhancedRecoverySite:
    """Enhanced recovery orchestrator with anti-detection and comprehensive capture"""
    
    SUPPORTED_EXTENSIONS = {
        # Web standard
        '.html', '.js', '.css', '.json', '.xml',
        # Images
        '.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.webp', '.avif',
        # Media
        '.mp4', '.webm', '.ogg', '.mp3', '.wav', '.m4a', '.aac',
        # Fonts
        '.woff', '.woff2', '.ttf', '.otf', '.eot',
        # 3D/Special
        '.wasm', '.gltf', '.glb', '.bin', '.gas', '.gpl', '.3d',
        '.ktx2', '.basis'
    }
    
    def __init__(self, config: EnhancedRecoveryConfig):
        self.config = config
        self.anti_detection = AntiDetectionManager(config)
        self.resource_capture = ResourceCaptureManager(config, self.anti_detection)
        
        self.seen_urls: Set[str] = set()
        self.failed_urls: Set[str] = set()
        self.downloaded_files: Dict[str, str] = {}
        self.checkpoint_data: dict = self._load_checkpoint()
        
        # Setup logging
        if config.log_file:
            file_handler = logging.FileHandler(config.log_file)
            file_handler.setFormatter(
                logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            )
            logging.getLogger().addHandler(file_handler)
    
    def _load_checkpoint(self) -> dict:
        """Load checkpoint data if it exists"""
        if not self.config.checkpoint_file or not self.config.checkpoint_file.exists():
            return {}
        try:
            with open(self.config.checkpoint_file) as f:
                return json.load(f)
        except Exception as e:
            logging.warning(f"Failed to load checkpoint: {e}")
            return {}
    
    def _save_checkpoint(self):
        """Save current progress to checkpoint file"""
        if not self.config.checkpoint_file:
            return
        data = {
            'seen_urls': list(self.seen_urls),
            'failed_urls': list(self.failed_urls),
            'downloaded_files': self.downloaded_files,
            'captured_resources': list(self.resource_capture.captured_resources),
            'timestamp': datetime.now().isoformat()
        }
        try:
            with open(self.config.checkpoint_file, 'w') as f:
                json.dump(data, f)
        except Exception as e:
            logging.error(f"Failed to save checkpoint: {e}")
    
    async def _handle_response(self, response: Response):
        """Process and save responses with enhanced error handling"""
        if not response.ok:
            self.failed_urls.add(response.url)
            return
        
        # robots.txt checks removed — always attempt to save responses
        
        try:
            url = response.url
            content_type = response.headers.get('content-type', '')
            
            # Check if URL ends with supported extension
            parsed = urlparse(url)
            path = parsed.path.lower()
            if not any(path.endswith(ext) for ext in self.SUPPORTED_EXTENSIONS) and \
               'text/html' not in content_type:
                return
            
            # Determine local path
            local_path = self.config.get_save_path(url)
            
            # Ensure parent directory exists with proper permissions
            try:
                local_path.parent.mkdir(parents=True, exist_ok=True)
            except PermissionError as e:
                logging.error(f"Permission denied creating directory {local_path.parent}: {e}")
                self.failed_urls.add(url)
                return
            
            # Save response body
            try:
                body = await response.body()
                
                # Check if file already exists and is a directory
                if local_path.exists() and local_path.is_dir():
                    # If it's a directory, append index.html to the path
                    local_path = local_path / 'index.html'
                    local_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Check for Brotli compression
                content_encoding = response.headers.get('Content-Encoding', '').lower()
                if 'br' in content_encoding:
                    try:
                        body = brotli.decompress(body)
                        logging.info(f"Decompressed Brotli content for {url}")
                    except Exception as e:
                        logging.warning(f"Failed to decompress Brotli for {url}: {e}")
                
                async with aiofiles.open(local_path, 'wb') as f:
                    await f.write(body)
                
                self.downloaded_files[url] = str(local_path)
                self.resource_capture.captured_resources.add(url)
                logging.info(f"Saved {url} -> {local_path}")
                
                # Capture additional resources from CSS/JS files
                if content_type.startswith('text/css'):
                    await self._capture_css_resources(body.decode('utf-8', errors='ignore'), url)
                elif content_type.startswith('application/javascript') or url.endswith('.js'):
                    await self._capture_js_resources(body.decode('utf-8', errors='ignore'), url)
                
                return
            except PermissionError as e:
                logging.error(f"Permission denied saving {url} to {local_path}: {e}")
                self.failed_urls.add(url)
                return
            except Exception as e:
                logging.warning(f"response.body() failed for {url}: {e} -- attempting HTTP fallback")
                try:
                    await self._download_via_http(url)
                    return
                except Exception as e2:
                    logging.error(f"HTTP fallback also failed for {url}: {e2}")
                    self.failed_urls.add(url)
                    return
        
        except Exception as e:
            logging.error(f"Failed to save {response.url}: {e}")
            self.failed_urls.add(response.url)
    
    async def _capture_css_resources(self, css_content: str, base_url: str):
        """Capture resources referenced in CSS"""
        if not self.config.capture_css_imports:
            return
        
        urls = await self.resource_capture.capture_css_imports(css_content, base_url)
        for url in urls:
            if url not in self.seen_urls:
                self.seen_urls.add(url)
                # Schedule for download
                asyncio.create_task(self._download_resource(url))
    
    async def _capture_js_resources(self, js_content: str, base_url: str):
        """Capture resources referenced in JavaScript"""
        if not self.config.capture_js_imports:
            return
        
        urls = await self.resource_capture.capture_js_imports(js_content, base_url)
        for url in urls:
            if url not in self.seen_urls:
                self.seen_urls.add(url)
                # Schedule for download
                asyncio.create_task(self._download_resource(url))
    
    async def _download_resource(self, url: str):
        """Download a single resource"""
        try:
            headers = self.anti_detection.get_headers(url)
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers) as resp:
                    if resp.status == 200:
                        local_path = self.config.get_save_path(url)
                        local_path.parent.mkdir(parents=True, exist_ok=True)
                        
                        async with aiofiles.open(local_path, 'wb') as f:
                            async for chunk in resp.content.iter_chunked(8192):
                                await f.write(chunk)
                        
                        self.downloaded_files[url] = str(local_path)
                        logging.info(f"Downloaded resource: {url}")
        except Exception as e:
            logging.warning(f"Failed to download resource {url}: {e}")
            self.failed_urls.add(url)
    
    async def _download_via_http(self, url: str):
        """Download a binary resource using aiohttp"""
        parsed = urlparse(url)
        rel_path = parsed.path.lstrip('/') or 'index'
        
        # Ensure extension for known media types
        _, ext = os.path.splitext(rel_path)
        if not ext:
            rel_path += '.bin'
        
        local_path = self.config.get_save_path(url)
        
        # Ensure parent directory exists with proper permissions
        try:
            local_path.parent.mkdir(parents=True, exist_ok=True)
        except PermissionError as e:
            logging.error(f"Permission denied creating directory {local_path.parent}: {e}")
            self.failed_urls.add(url)
            return
        
        # Check if file already exists and is a directory
        if local_path.exists() and local_path.is_dir():
            local_path = local_path / 'index.html'
            local_path.parent.mkdir(parents=True, exist_ok=True)
        
        timeout = aiohttp.ClientTimeout(total=self.config.timeout)
        headers = self.anti_detection.get_headers(url)
        
        try:
            async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
                async with session.get(url) as resp:
                    if resp.status != 200:
                        logging.error(f"HTTP download failed {url} -> status {resp.status}")
                        self.failed_urls.add(url)
                        return
                    
                    # Stream to file with Brotli decompression support
                    content_encoding = resp.headers.get('Content-Encoding', '').lower()
                    if 'br' in content_encoding:
                        # For Brotli, we need to read all data first
                        data = await resp.read()
                        try:
                            data = brotli.decompress(data)
                            logging.info(f"Decompressed Brotli content for {url}")
                        except Exception as e:
                            logging.warning(f"Failed to decompress Brotli for {url}: {e}")
                        
                        async with aiofiles.open(local_path, 'wb') as f:
                            await f.write(data)
                    else:
                        # Stream normally for non-Brotli content
                        async with aiofiles.open(local_path, 'wb') as f:
                            async for chunk in resp.content.iter_chunked(64 * 1024):
                                await f.write(chunk)
            
            self.downloaded_files[url] = str(local_path)
            logging.info(f"[http] Saved {url} -> {local_path}")
        
        except PermissionError as e:
            logging.error(f"Permission denied saving {url} to {local_path}: {e}")
            self.failed_urls.add(url)
        except Exception as e:
            logging.error(f"Exception downloading {url} via http: {e}")
            if local_path.exists():
                try:
                    local_path.unlink()
                except Exception:
                    pass
            self.failed_urls.add(url)
    
    async def _crawl_page(self, page: Page, url: str, depth: int = 0):
        """Crawl a page with enhanced resource capture"""
        if depth > self.config.max_depth or url in self.seen_urls:
            return
        
        # Anti-detection delay
        if self.config.anti_detection:
            delay = self.anti_detection.get_delay()
            if delay > 0:
                await asyncio.sleep(delay)
        
        self.seen_urls.add(url)
        logging.info(f"🔍 Crawling {url} (depth {depth})")
        
        try:
            # Set user agent if anti-detection is enabled
            if self.config.anti_detection:
                user_agent = self.anti_detection.get_random_user_agent()
                await page.set_extra_http_headers({'User-Agent': user_agent})
            
            # Subscribe to response events before navigation
            page.on('response', self._handle_response)
            
            # Navigate and wait for network idle
            logging.info(f"📡 Navegando para {url}...")
            response = await page.goto(url, wait_until='networkidle', timeout=self.config.timeout * 1000)
            
            if response and response.ok:
                logging.info(f"✅ Página carregada com sucesso: {url}")
                
                # IMPORTANTE: Salvar a página principal manualmente se não foi capturada pelo response handler
                await self._save_main_page(page, url)
            else:
                logging.warning(f"⚠️ Falha ao carregar página: {url}")
                self.failed_urls.add(url)
                return
            
            # Enhanced scrolling to trigger lazy loading
            logging.info(f"📜 Fazendo scroll para carregar conteúdo lazy...")
            await self._scroll_page(page)
            
            # Capture service workers
            logging.info(f"🔧 Capturando service workers...")
            sw_urls = await self.resource_capture.capture_service_workers(page)
            for sw_url in sw_urls:
                if sw_url not in self.seen_urls:
                    self.seen_urls.add(sw_url)
                    asyncio.create_task(self._download_resource(sw_url))
            
            # Capture iframe content
            logging.info(f"🖼️ Capturando conteúdo de iframes...")
            iframe_urls = await self.resource_capture.capture_iframe_content(page)
            for iframe_url in iframe_urls:
                if iframe_url not in self.seen_urls:
                    self.seen_urls.add(iframe_url)
                    await self._crawl_page(page, iframe_url, depth + 1)
            
            # Extract and follow same-origin links
            logging.info(f"🔗 Extraindo links da mesma origem...")
            same_origin_links = await self._extract_links(page, url)
            logging.info(f"📋 Encontrados {len(same_origin_links)} links para processar")
            
            for i, link in enumerate(same_origin_links, 1):
                logging.info(f"🔗 Processando link {i}/{len(same_origin_links)}: {link}")
                await self._crawl_page(page, link, depth + 1)
                
        except Exception as e:
            logging.error(f"❌ Falha ao fazer crawl de {url}: {e}")
            self.failed_urls.add(url)
            
        finally:
            # Save progress
            self._save_checkpoint()
    
    async def _save_main_page(self, page: Page, url: str):
        """Salva a página principal manualmente se necessário"""
        try:
            # Verificar se a página já foi salva
            local_path = self.config.get_save_path(url)
            if local_path.exists() and local_path.is_file():
                logging.info(f"📄 Página já salva: {local_path}")
                return
            
            # Obter conteúdo HTML da página
            content = await page.content()
            
            # Garantir que o diretório existe
            local_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Salvar o conteúdo
            with open(local_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            self.downloaded_files[url] = str(local_path)
            logging.info(f"💾 Página principal salva: {url} -> {local_path}")
            
        except Exception as e:
            logging.error(f"❌ Erro ao salvar página principal {url}: {e}")
            self.failed_urls.add(url)
    
    async def _scroll_page(self, page: Page):
        """Enhanced scrolling to trigger lazy loading"""
        try:
            # Progressive scrolling with random delays
            await page.evaluate("""
                async () => {
                    await new Promise((resolve) => {
                        let totalHeight = 0;
                        const distance = 100;
                        const timer = setInterval(() => {
                            const scrollHeight = document.body.scrollHeight;
                            window.scrollBy(0, distance);
                            totalHeight += distance;
                            
                            if(totalHeight >= scrollHeight){
                                clearInterval(timer);
                                resolve();
                            }
                        }, 100);
                    });
                }
            """)
            
            # Force scroll to bottom and wait
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(2000)
            
            # Scroll back to top
            await page.evaluate("window.scrollTo(0, 0)")
            await page.wait_for_timeout(1000)
            
            # Random scroll positions for better coverage
            for _ in range(3):
                random_y = random.randint(0, await page.evaluate("document.body.scrollHeight"))
                await page.evaluate(f"window.scrollTo(0, {random_y})")
                await page.wait_for_timeout(500)
                
        except Exception as e:
            logging.warning(f"Scroll failed: {e}")
    
    async def _extract_links(self, page: Page, base_url: str) -> List[str]:
        """Extract same-origin links from page"""
        base_host = urlparse(base_url).netloc
        
        # Get all links and normalize them
        links = await page.evaluate("""
            () => Array.from(document.querySelectorAll('a[href]'))
                      .map(a => a.href)
        """)
        
        # Filter same-origin links
        same_origin = []
        for link in links:
            try:
                parsed = urlparse(link)
                if parsed.netloc == base_host:
                    same_origin.append(link)
            except Exception:
                continue
                
        return same_origin
    
    async def recover(self):
        """Main recovery process with enhanced features"""
        logging.info("🚀 Iniciando processo de recuperação...")
        logging.info(f"📁 Diretório de saída: {self.config.out_dir}")
        logging.info(f"🌐 URL de entrada: {self.config.url}")
        
        self.config.out_dir.mkdir(parents=True, exist_ok=True)
        
        async with async_playwright() as p:
            # Launch browser with anti-detection options
            browser_options = {}
            if self.config.anti_detection:
                browser_options.update({
                    'headless': True,
                    'args': [
                        '--no-sandbox',
                        '--disable-blink-features=AutomationControlled',
                        '--disable-features=VizDisplayCompositor'
                    ]
                })
            
            logging.info("🌐 Iniciando navegador...")
            browser = await p.chromium.launch(**browser_options)
            context = await browser.new_context()
            page = await context.new_page()
            
            # Start crawling from entry URL
            logging.info("🔍 Iniciando crawl da página principal...")
            await self._crawl_page(page, self.config.url)
            
            # Process any remaining failed URLs with retry strategies
            if self.failed_urls:
                logging.info(f"🔄 Processando {len(self.failed_urls)} URLs que falharam...")
                await self._retry_failed_urls(context)
            
            logging.info("🔚 Fechando navegador...")
            await browser.close()
            
        if self.config.compress:
            logging.info("📦 Criando arquivo compactado...")
            self._create_archive()
            
        logging.info("📊 Gerando relatório final...")
        self._write_summary()
        
        logging.info("✅ Processo de recuperação concluído!")
    
    async def _retry_failed_urls(self, context):
        """Retry failed URLs with different strategies"""
        logging.info(f"🔄 Tentando novamente {len(self.failed_urls)} URLs que falharam...")
        
        retry_page = await context.new_page()
        retry_count = 0
        
        for url in self.failed_urls.copy():
            retry_count += 1
            logging.info(f"🔄 Tentativa {retry_count}/{len(self.failed_urls)}: {url}")
            
            try:
                # Anti-detection delay
                if self.config.anti_detection:
                    delay = self.anti_detection.get_delay()
                    if delay > 0:
                        logging.info(f"⏳ Aguardando {delay:.1f}s (anti-detection)...")
                        await asyncio.sleep(delay)
                
                # Set custom headers
                headers = self.anti_detection.get_headers(url)
                await retry_page.set_extra_http_headers(headers)
                
                # Determine timeout based on content type
                is_video = any(ext in url.lower() for ext in ['.webm', '.mp4', '.mov'])
                timeout = 300 if is_video else self.config.timeout
                
                logging.info(f"📡 Tentando baixar {url} (timeout: {timeout}s)...")
                response = await retry_page.goto(
                    url, 
                    wait_until='domcontentloaded', 
                    timeout=timeout * 1000
                )
                
                if response and response.ok:
                    await self._handle_response(response)
                    self.failed_urls.remove(url)
                    if is_video:
                        logging.info(f"🎥 Vídeo baixado com sucesso: {url}")
                    else:
                        logging.info(f"✅ URL baixada com sucesso: {url}")
                else:
                    logging.warning(f"⚠️ Falha no retry de {url}: status {response.status if response else 'N/A'}")
                    
            except Exception as e:
                logging.warning(f"❌ Retry falhou para {url}: {e}")
        
        logging.info(f"🔄 Retry concluído. {len(self.failed_urls)} URLs ainda falharam.")
    
    def _create_archive(self):
        """Create ZIP archive of recovered site"""
        archive_path = self.config.out_dir.with_suffix('.zip')
        logging.info(f"Creating archive {archive_path}")
        
        with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            for root, _, files in os.walk(self.config.out_dir):
                for file in files:
                    file_path = Path(root) / file
                    arc_path = file_path.relative_to(self.config.out_dir)
                    zf.write(file_path, arc_path)
    
    def _write_summary(self):
        """Write enhanced recovery summary"""
        summary = {
            'timestamp': datetime.now().isoformat(),
            'config': {
                'url': self.config.url,
                'out_dir': str(self.config.out_dir),
                'max_depth': self.config.max_depth,
                'anti_detection': self.config.anti_detection,
                'capture_iframes': self.config.capture_iframes,
                'capture_service_workers': self.config.capture_service_workers
            },
            'stats': {
                'pages_visited': len(self.seen_urls),
                'files_downloaded': len(self.downloaded_files),
                'resources_captured': len(self.resource_capture.captured_resources),
                'failed_urls': len(self.failed_urls),
            },
            'failed_urls': list(self.failed_urls),
            'captured_resources': list(self.resource_capture.captured_resources)
        }
        
        summary_path = self.config.out_dir / 'recovery_summary.json'
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        # Imprimir resumo no console
        print("\n" + "="*60)
        print("📊 RESUMO DA RECUPERAÇÃO")
        print("="*60)
        print(f"🌐 URL: {self.config.url}")
        print(f"📁 Diretório: {self.config.out_dir}")
        print(f"📄 Páginas visitadas: {len(self.seen_urls)}")
        print(f"💾 Arquivos baixados: {len(self.downloaded_files)}")
        print(f"🔧 Recursos capturados: {len(self.resource_capture.captured_resources)}")
        print(f"❌ URLs que falharam: {len(self.failed_urls)}")
        
        if self.failed_urls:
            print(f"\n❌ URLs que falharam:")
            for url in list(self.failed_urls)[:10]:  # Mostrar apenas as primeiras 10
                print(f"  - {url}")
            if len(self.failed_urls) > 10:
                print(f"  ... e mais {len(self.failed_urls) - 10} URLs")
        
        print(f"\n📄 Relatório salvo em: {summary_path}")
        print("="*60)
        
        logging.info(f"📊 Resumo salvo em: {summary_path}")

def main():
    parser = argparse.ArgumentParser(description=__doc__, 
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('url', help='Starting URL to recover')
    parser.add_argument('--out-dir', type=Path, default='recovered_site',
                       help='Output directory')
    parser.add_argument('--force', action='store_true',
                       help='Force redownload of existing files')
    parser.add_argument('--max-depth', type=int, default=10,
                       help='Maximum crawl depth')
    parser.add_argument('--workers', type=int, default=4,
                       help='Number of parallel workers')
    parser.add_argument('--timeout', type=int, default=30,
                       help='Request timeout in seconds')
    
    # Anti-detection options
    parser.add_argument('--anti-detection', action='store_true',
                       help='Enable anti-detection features')
    # Note: robots.txt handling removed; option omitted
    parser.add_argument('--capture-iframes', action='store_true',
                       help='Capture content inside iframes')
    parser.add_argument('--capture-service-workers', action='store_true',
                       help='Capture Service Worker files')
    parser.add_argument('--random-delays', action='store_true',
                       help='Add random delays between requests')
    parser.add_argument('--user-agent', type=Path,
                       help='Custom user agent file (one per line)')
    
    # Resource filtering options
    parser.add_argument('--ignore-extensions',
                       help='Comma-separated list of extensions to ignore')
    parser.add_argument('--max-file-size', type=int, metavar='MB',
                       help='Maximum file size to download in MB')
    parser.add_argument('--skip-media', action='store_true',
                       help='Skip all media files')
    parser.add_argument('--skip-fonts', action='store_true',
                       help='Skip font files')
    
    # Organization options
    parser.add_argument('--external-dir', default='_external',
                       help='Directory for external domain files')
    parser.add_argument('--organize-by-type', action='store_true',
                       help='Organize files by type')
    
    # Other options
    parser.add_argument('--checkpoint', type=Path,
                       help='Checkpoint file to resume from')
    parser.add_argument('--log', type=Path,
                       help='Log file')
    parser.add_argument('--compress', action='store_true',
                       help='Create ZIP archive')
    
    args = parser.parse_args()
    
    # Process ignore extensions
    ignore_extensions = set()
    if args.ignore_extensions:
        ignore_extensions = {ext.strip().lower() for ext in args.ignore_extensions.split(',')}
    
    # Convert max file size from MB to bytes
    max_file_size = None
    if args.max_file_size:
        max_file_size = args.max_file_size * 1024 * 1024
    
    config = EnhancedRecoveryConfig(
        url=args.url,
        out_dir=args.out_dir,
        force=args.force,
        max_depth=args.max_depth,
        workers=args.workers,
        timeout=args.timeout,
        ignore_extensions=ignore_extensions,
        max_file_size=max_file_size,
        external_dir=args.external_dir,
        skip_media=args.skip_media,
        skip_fonts=args.skip_fonts,
        organize_by_type=args.organize_by_type,
        checkpoint_file=args.checkpoint,
        log_file=args.log,
        compress=args.compress,
        anti_detection=args.anti_detection,
    # respect_robots removed from CLI/config
        capture_iframes=args.capture_iframes,
        capture_service_workers=args.capture_service_workers,
        random_delays=args.random_delays,
        user_agent_file=args.user_agent
    )
    
    recovery = EnhancedRecoverySite(config)
    asyncio.run(recovery.recover())

if __name__ == '__main__':
    main()
