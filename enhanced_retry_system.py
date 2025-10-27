#!/usr/bin/env python3
"""
enhanced_retry_system.py - Sistema de retry robusto baseado nos arquivos antigos

Combina as melhores estratégias dos scripts antigos:
- Múltiplas estratégias por tipo de arquivo (Font, Video, CDN)
- Headers customizados para diferentes domínios
- Suporte a Brotli decompression
- Normalização de URLs com escape sequences
- Fallback com Selenium para CDNs restritivos
- Download resumível para arquivos grandes

Usage:
    python enhanced_retry_system.py --input failed_urls.json --out-dir downloaded_site
"""

import asyncio
import aiohttp
import aiofiles
import brotli
import json
import logging
import os
import re
import requests
from pathlib import Path
from typing import Dict, List, Set, Optional, Union
from urllib.parse import urlparse, unquote
from dataclasses import dataclass
import argparse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

@dataclass
class RetryStrategy:
    """Base class for retry strategies"""
    name: str
    mime_types: Set[str]
    extensions: Set[str]
    headers: Dict[str, str]
    timeout: int
    max_retries: int
    
    async def download(self, url: str, site_root: Path) -> bool:
        """Download a file keeping its original site structure"""
        parsed = urlparse(url)
        path_parts = parsed.path.strip("/").split("/")
        
        # Calculate destination path preserving site structure
        if parsed.netloc == "kprverse.com":
            # URLs do domínio principal vão direto para a raiz
            dest_path = site_root.joinpath(*path_parts)
        else:
            # URLs de outros domínios vão para pasta com nome do domínio
            dest_path = site_root.joinpath(parsed.netloc, *path_parts)
            
        return await self._do_download(url, dest_path)
        
    async def _do_download(self, url: str, dest_path: Path) -> bool:
        raise NotImplementedError

class FontRetryStrategy(RetryStrategy):
    """Strategy for recovering web fonts with CORS issues"""
    
    def __init__(self):
        super().__init__(
            name="Font",
            mime_types={"font/*", "application/font-woff", "application/font-woff2"},
            extensions={".woff", ".woff2", ".ttf", ".otf", ".eot"},
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/96.0.4664.45",
                "Accept": "*/*",
                "Accept-Encoding": "gzip, deflate, br",
                "Origin": "null",  # Important for CORS
                "Referer": ""  # Will be set per request
            },
            timeout=30,
            max_retries=3
        )
    
    async def _do_download(self, url: str, dest_path: Path) -> bool:
        # Try multiple origins/referers
        origins = [
            "https://kprverse.com",
            "http://localhost:8001",
            None  # Try without origin
        ]
        
        for origin in origins:
            headers = self.headers.copy()
            if origin:
                headers["Origin"] = origin
                headers["Referer"] = f"{origin}/"
            
            try:
                timeout = aiohttp.ClientTimeout(total=self.timeout)
                async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
                    async with session.get(url) as resp:
                        if resp.status == 200:
                            dest_path.parent.mkdir(parents=True, exist_ok=True)
                            
                            # Handle Brotli compression
                            content_encoding = resp.headers.get('Content-Encoding', '').lower()
                            data = await resp.read()
                            if 'br' in content_encoding:
                                try:
                                    data = brotli.decompress(data)
                                    logging.info(f"Decompressed Brotli font: {url}")
                                except Exception as e:
                                    logging.warning(f"Failed to decompress Brotli font {url}: {e}")
                            
                            async with aiofiles.open(dest_path, 'wb') as f:
                                await f.write(data)
                            
                            logging.info(f"Font saved: {dest_path}")
                            return True
            except Exception as e:
                logging.warning(f"Font download attempt failed with origin {origin}: {e}")
        
        return False

class VideoRetryStrategy(RetryStrategy):
    """Strategy for recovering large video files"""
    
    def __init__(self):
        super().__init__(
            name="Video",
            mime_types={"video/*"},
            extensions={".webm", ".mp4", ".mov", ".avi", ".mkv"},
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/96.0.4664.45",
                "Accept": "*/*",
                "Range": "bytes=0-"  # For resumable downloads
            },
            timeout=600,  # 10 minutes
            max_retries=5
        )
    
    async def _do_download(self, url: str, dest_path: Path) -> bool:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        
        # First, try to get content length
        try:
            timeout = aiohttp.ClientTimeout(total=30)
            async with aiohttp.ClientSession() as session:
                async with session.head(url, headers=self.headers) as resp:
                    total_size = int(resp.headers.get('content-length', 0))
        except:
            total_size = 0
        
        # Download with progress and resume capability
        downloaded = 0
        for attempt in range(self.max_retries):
            if downloaded > 0:
                self.headers['Range'] = f'bytes={downloaded}-'
            
            try:
                timeout = aiohttp.ClientTimeout(total=self.timeout)
                async with aiohttp.ClientSession(headers=self.headers, timeout=timeout) as session:
                    async with session.get(url) as resp:
                        if resp.status in (200, 206):
                            mode = 'ab' if downloaded > 0 else 'wb'
                            async with aiofiles.open(dest_path, mode) as f:
                                async for chunk in resp.content.iter_chunked(8192):
                                    await f.write(chunk)
                                    downloaded += len(chunk)
                                    
                                    # Show progress for large files
                                    if total_size > 0:
                                        progress = (downloaded / total_size) * 100
                                        if downloaded % (1024 * 1024) == 0:  # Every MB
                                            logging.info(f"Download progress: {progress:.1f}% ({downloaded}/{total_size})")
                            
                            if total_size == 0 or downloaded >= total_size:
                                logging.info(f"Video downloaded successfully: {url}")
                                return True
            except Exception as e:
                logging.warning(f"Video download attempt {attempt + 1} failed: {e}")
                await asyncio.sleep(5)  # Wait before retry
        
        return False

class CDNRetryStrategy(RetryStrategy):
    """Strategy for recovering CDN-hosted files with restrictions"""
    
    def __init__(self):
        super().__init__(
            name="CDN",
            mime_types={"*/*"},
            extensions=set(),  # Handles any extension
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/96.0.4664.45",
                "Accept": "*/*",
                "Accept-Encoding": "gzip, deflate, br"
            },
            timeout=120,
            max_retries=3
        )
        
        # Common CDN domains and their required headers
        self.cdn_configs = {
            "storyblok.com": {
                "Referer": "https://kprverse.com/",
                "Origin": "https://kprverse.com"
            },
            "amazonaws.com": {
                "Referer": "https://kprverse.com/",
                "Origin": "https://kprverse.com"
            },
            "cloudfront.net": {
                "Referer": "https://kprverse.com/",
                "Origin": "https://kprverse.com"
            },
            "jsdelivr.net": {
                "Referer": "https://kprverse.com/",
                "Origin": "https://kprverse.com"
            }
        }
    
    async def _do_download(self, url: str, dest_path: Path) -> bool:
        parsed_url = urlparse(url)
        
        # Find matching CDN config
        cdn_headers = {}
        for cdn_domain, headers in self.cdn_configs.items():
            if cdn_domain in parsed_url.netloc:
                cdn_headers = headers
                break
        
        headers = {**self.headers, **cdn_headers}
        
        # Try with aiohttp first
        if await self._download_with_aiohttp(url, dest_path, headers):
            return True
        
        # Fallback to requests for problematic CDNs
        return await self._download_with_requests(url, dest_path, headers)
    
    async def _download_with_aiohttp(self, url: str, dest_path: Path, headers: Dict) -> bool:
        try:
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        dest_path.parent.mkdir(parents=True, exist_ok=True)
                        
                        # Handle Brotli compression
                        content_encoding = resp.headers.get('Content-Encoding', '').lower()
                        data = await resp.read()
                        if 'br' in content_encoding:
                            try:
                                data = brotli.decompress(data)
                                logging.info(f"Decompressed Brotli CDN content: {url}")
                            except Exception as e:
                                logging.warning(f"Failed to decompress Brotli CDN content {url}: {e}")
                        
                        async with aiofiles.open(dest_path, 'wb') as f:
                            await f.write(data)
                        
                        logging.info(f"CDN content saved: {dest_path}")
                        return True
        except Exception as e:
            logging.warning(f"aiohttp CDN download failed: {e}")
        return False
    
    async def _download_with_requests(self, url: str, dest_path: Path, headers: Dict) -> bool:
        """Use requests as fallback for heavily restricted CDNs"""
        try:
            response = requests.get(url, headers=headers, timeout=self.timeout, stream=True)
            if response.status_code == 200:
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Handle Brotli compression
                content_encoding = response.headers.get('Content-Encoding', '').lower()
                if 'br' in content_encoding:
                    # For Brotli with requests, we need to read all data first
                    data = response.content
                    try:
                        data = brotli.decompress(data)
                        logging.info(f"Decompressed Brotli CDN content (requests): {url}")
                    except Exception as e:
                        logging.warning(f"Failed to decompress Brotli CDN content (requests) {url}: {e}")
                    
                    with open(dest_path, 'wb') as f:
                        f.write(data)
                else:
                    # Stream normally
                    with open(dest_path, 'wb') as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            if chunk:
                                f.write(chunk)
                
                logging.info(f"CDN content saved (requests): {dest_path}")
                return True
        except Exception as e:
            logging.warning(f"requests CDN download failed: {e}")
        return False

class EnhancedRetryManager:
    """Manages recovery of failed downloads with multiple strategies"""
    
    def __init__(self, out_dir: Union[str, Path]):
        self.out_dir = Path(out_dir)
        self.strategies = {
            'font': FontRetryStrategy(),
            'video': VideoRetryStrategy(),
            'cdn': CDNRetryStrategy()
        }
        
        # Statistics
        self.stats = {
            'total_attempted': 0,
            'successful': 0,
            'failed': 0,
            'by_strategy': {name: 0 for name in self.strategies.keys()}
        }
    
    def _get_strategy(self, url: str) -> RetryStrategy:
        """Determine appropriate strategy based on URL and file extension"""
        ext = Path(urlparse(url).path).suffix.lower()
        
        if ext in self.strategies["font"].extensions:
            return self.strategies["font"]
        elif ext in self.strategies["video"].extensions:
            return self.strategies["video"]
        
        # Check for CDN domains
        parsed = urlparse(url)
        cdn_domains = ("storyblok.com", "amazonaws.com", "cloudfront.net", "jsdelivr.net")
        if any(cdn in parsed.netloc for cdn in cdn_domains):
            return self.strategies["cdn"]
        
        # Default to CDN strategy as it's most flexible
        return self.strategies["cdn"]
    
    def _clean_url(self, url: str) -> str:
        """Clean URL based on retry_quickfix.py logic"""
        # Normalize escape sequences
        s = url.replace('\\u002F', '/')
        s = s.replace('\\/', '/')
        s = s.replace('\\\\', '/')
        s = s.replace('\\', '/')
        s = s.replace('http:/', 'http://').replace('https:/', 'https://')
        
        # Look for known hosts anywhere
        known_hosts = ['a.storyblok.com', 'cdn.jsdelivr.net', 'cdn.storyblok.com', 'storyblok.com']
        for host in known_hosts:
            idx = s.find(host)
            if idx != -1:
                rest = s[idx + len(host):]
                if not rest.startswith('/'):
                    rest = '/' + rest.lstrip('/\\')
                return 'https://' + host + rest
        
        # Fallback: if /journal/host/ style
        m = re.search(r'/journal/([a-z0-9.-]+)(/.*)', s)
        if m:
            host = m.group(1)
            rest = m.group(2)
            return 'https://' + host + rest
        
        return url
    
    async def recover_url(self, url: str) -> bool:
        """Attempt to recover a single failed URL"""
        strategy = self._get_strategy(url)
        cleaned_url = self._clean_url(url)
        
        logging.info(f"Attempting to recover {url} -> {cleaned_url} using {strategy.name} strategy")
        
        self.stats['total_attempted'] += 1
        
        try:
            success = await strategy.download(cleaned_url, self.out_dir)
            if success:
                self.stats['successful'] += 1
                self.stats['by_strategy'][strategy.name.lower()] += 1
                logging.info(f"✅ Successfully recovered: {url}")
            else:
                self.stats['failed'] += 1
                logging.warning(f"❌ Failed to recover: {url}")
            return success
        except Exception as e:
            self.stats['failed'] += 1
            logging.error(f"❌ Error recovering {url}: {e}")
            return False
    
    async def recover_all(self, failed_urls: List[str], max_concurrent: int = 5):
        """Recover all failed URLs with progress tracking and concurrency control"""
        if not failed_urls:
            logging.info("No failed URLs to recover")
            return
        
        logging.info(f"Starting recovery of {len(failed_urls)} failed URLs...")
        logging.info(f"Using max {max_concurrent} concurrent downloads")
        
        # Create semaphore to limit concurrent downloads
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def recover_with_semaphore(url: str):
            async with semaphore:
                return await self.recover_url(url)
        
        # Process URLs in batches
        tasks = [recover_with_semaphore(url) for url in failed_urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Count results
        successful = sum(1 for r in results if r is True)
        failed = len(results) - successful
        
        # Print final statistics
        logging.info("\n" + "="*60)
        logging.info("RECOVERY STATISTICS")
        logging.info("="*60)
        logging.info(f"Total attempted: {self.stats['total_attempted']}")
        logging.info(f"Successful: {self.stats['successful']}")
        logging.info(f"Failed: {self.stats['failed']}")
        logging.info(f"Success rate: {(self.stats['successful']/self.stats['total_attempted']*100):.1f}%")
        logging.info("\nBy strategy:")
        for strategy, count in self.stats['by_strategy'].items():
            if count > 0:
                logging.info(f"  {strategy}: {count}")
        logging.info("="*60)

async def main():
    parser = argparse.ArgumentParser(description="Enhanced retry system for failed downloads")
    parser.add_argument("--input", required=True, help="JSON file containing failed downloads")
    parser.add_argument("--out-dir", required=True, type=Path, help="Output directory for recovered files")
    parser.add_argument("--max-concurrent", type=int, default=5, help="Maximum concurrent downloads")
    args = parser.parse_args()
    
    # Load failed downloads
    try:
        with open(args.input, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if isinstance(data, dict):
            if "failed_urls" in data:
                urls = data["failed_urls"]
            elif "failed" in data:
                urls = [entry["url"] for entry in data["failed"]]
            else:
                urls = []
        elif isinstance(data, list):
            urls = [entry.get("url") for entry in data if entry.get("url")]
        else:
            urls = []
        
        if not urls:
            logging.error("No failed URLs found in input file")
            return
        
        logging.info(f"Loaded {len(urls)} failed URLs from {args.input}")
        
    except Exception as e:
        logging.error(f"Error loading failed URLs: {e}")
        return
    
    # Run recovery
    manager = EnhancedRetryManager(args.out_dir)
    await manager.recover_all(urls, args.max_concurrent)

if __name__ == "__main__":
    asyncio.run(main())
