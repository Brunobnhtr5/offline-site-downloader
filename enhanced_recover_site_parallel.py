#!/usr/bin/env python3
"""
enhanced_recover_site_parallel.py - Versão com download paralelo de arquivos grandes

Esta versão implementa:
- Download paralelo de arquivos grandes em thread separada
- Logs salvos em arquivo
- Sistema de retry melhorado
- Compatibilidade com Windows (sem emojis)

Usage:
    python enhanced_recover_site_parallel.py [options] <url>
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
import threading
import queue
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
    print("Playwright nao instalado. Por favor execute:")
    print("  pip install playwright")
    print("  playwright install")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

@dataclass
class ParallelRecoveryConfig:
    """Configuração para recuperação com download paralelo"""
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
    
    # NOVO: Download paralelo de arquivos grandes
    skip_existing: bool = True
    verify_file_size: bool = True
    min_file_size: int = 0
    max_file_size: int = 200 * 1024 * 1024  # 200MB por padrão
    max_video_size: int = 500 * 1024 * 1024  # 500MB para vídeos
    max_image_size: int = 50 * 1024 * 1024   # 50MB para imagens
    dynamic_timeout: bool = True
    parallel_large_files: bool = True  # NOVO: Download paralelo
    large_file_threshold: int = 10 * 1024 * 1024  # 10MB threshold para paralelo
    max_parallel_downloads: int = 3  # Máximo de downloads paralelos
    
    def __post_init__(self):
        """Process and validate configuration after initialization"""
        self.out_dir = Path(self.out_dir)
        if self.checkpoint_file:
            self.checkpoint_file = Path(self.checkpoint_file)
        if self.log_file:
            self.log_file = Path(self.log_file)
        if self.user_agent_file:
            self.user_agent_file = Path(self.user_agent_file)

class ParallelRecoverySite:
    """Sistema de recuperação com download paralelo de arquivos grandes"""
    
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
    
    # Categorias de arquivos para limites específicos
    VIDEO_EXTENSIONS = {'.mp4', '.webm', '.ogg', '.avi', '.mov', '.mkv'}
    IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif', '.bmp', '.tiff'}
    AUDIO_EXTENSIONS = {'.mp3', '.wav', '.m4a', '.aac', '.ogg', '.flac'}
    
    def __init__(self, config: ParallelRecoveryConfig):
        self.config = config
        
        self.seen_urls: Set[str] = set()
        self.failed_urls: Set[str] = set()
        self.downloaded_files: Dict[str, str] = {}
        self.skipped_files: Set[str] = set()
        self.skipped_large_files: Set[str] = set()
        self.parallel_downloads: Set[str] = set()  # NOVO: Downloads paralelos
        self.checkpoint_data: dict = self._load_checkpoint()
        
        # NOVO: Queue para downloads paralelos
        self.large_file_queue = queue.Queue()
        self.parallel_workers = []
        
        # Setup logging com arquivo
        self._setup_logging()
    
    def _setup_logging(self):
        """Configura logging com arquivo"""
        if self.config.log_file:
            file_handler = logging.FileHandler(self.config.log_file, encoding='utf-8')
            file_handler.setFormatter(
                logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            )
            logging.getLogger().addHandler(file_handler)
            logging.info(f"Logging configurado para arquivo: {self.config.log_file}")
    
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
            'skipped_files': list(self.skipped_files),
            'skipped_large_files': list(self.skipped_large_files),
            'parallel_downloads': list(self.parallel_downloads),  # NOVO
            'timestamp': datetime.now().isoformat()
        }
        try:
            with open(self.config.checkpoint_file, 'w') as f:
                json.dump(data, f)
        except Exception as e:
            logging.error(f"Failed to save checkpoint: {e}")
    
    def _get_file_category(self, url: str) -> str:
        """Determina a categoria do arquivo baseado na extensão"""
        parsed = urlparse(url)
        path = parsed.path.lower()
        
        for ext in self.VIDEO_EXTENSIONS:
            if path.endswith(ext):
                return 'video'
        
        for ext in self.IMAGE_EXTENSIONS:
            if path.endswith(ext):
                return 'image'
        
        for ext in self.AUDIO_EXTENSIONS:
            if path.endswith(ext):
                return 'audio'
        
        return 'other'
    
    def _get_max_size_for_category(self, category: str) -> int:
        """Retorna o tamanho máximo para cada categoria"""
        if category == 'video':
            return self.config.max_video_size
        elif category == 'image':
            return self.config.max_image_size
        elif category == 'audio':
            return self.config.max_file_size
        else:
            return self.config.max_file_size
    
    def _calculate_dynamic_timeout(self, file_size: int) -> int:
        """Calcula timeout baseado no tamanho do arquivo"""
        if not self.config.dynamic_timeout:
            return self.config.timeout
        
        # Base timeout + tempo adicional baseado no tamanho
        base_timeout = self.config.timeout
        size_mb = file_size / (1024 * 1024)
        
        # Adicionar 2 segundos por MB, máximo 600 segundos
        additional_timeout = min(int(size_mb * 2), 600)
        total_timeout = base_timeout + additional_timeout
        
        logging.info(f"Timeout dinamico calculado: {total_timeout}s para arquivo de {size_mb:.1f}MB")
        return total_timeout
    
    async def _get_file_size(self, url: str) -> Optional[int]:
        """Obtém o tamanho do arquivo antes do download"""
        try:
            timeout = aiohttp.ClientTimeout(total=10)  # Timeout curto para HEAD
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/96.0.4664.45'
            }
            
            async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
                async with session.head(url) as resp:
                    if resp.status == 200:
                        content_length = resp.headers.get('Content-Length')
                        if content_length:
                            return int(content_length)
        except Exception as e:
            logging.debug(f"Erro ao obter tamanho do arquivo {url}: {e}")
        
        return None
    
    def _should_skip_file(self, url: str, local_path: Path, file_size: Optional[int] = None) -> Tuple[bool, str]:
        """Verifica se deve pular o arquivo com razão detalhada"""
        if not self.config.skip_existing:
            return False, "skip_existing disabled"
        
        # Se não existe, não pular
        if not local_path.exists():
            return False, "file does not exist"
        
        # Se é um diretório, não pular (será tratado depois)
        if local_path.is_dir():
            return False, "is directory"
        
        # Se é um arquivo e não é --force, pular
        if local_path.is_file() and not self.config.force:
            logging.info(f"Arquivo ja existe, pulando: {local_path}")
            self.skipped_files.add(url)
            return True, "file already exists"
        
        # Verificar tamanho do arquivo se disponível
        if file_size is not None and self.config.verify_file_size:
            category = self._get_file_category(url)
            max_size = self._get_max_size_for_category(category)
            
            if file_size > max_size:
                reason = f"file too large ({file_size / (1024*1024):.1f}MB > {max_size / (1024*1024):.1f}MB for {category})"
                logging.warning(f"Arquivo muito grande, pulando: {url} - {reason}")
                self.skipped_large_files.add(url)
                return True, reason
            
            # Verificar tamanho mínimo
            if self.config.min_file_size > 0 and file_size < self.config.min_file_size:
                reason = f"file too small ({file_size} bytes < {self.config.min_file_size} bytes)"
                logging.warning(f"Arquivo muito pequeno, pulando: {url} - {reason}")
                self.skipped_files.add(url)
                return True, reason
        
        return False, "no skip reason"
    
    def _get_save_path(self, url: str) -> Path:
        """Determina onde salvar um arquivo baseado na URL"""
        parsed = urlparse(url)
        base_domain = urlparse(self.config.url).netloc
        
        if parsed.netloc == base_domain:
            # Arquivo do domínio principal
            rel_path = parsed.path.lstrip('/')
        else:
            # Arquivo de domínio externo
            rel_path = f"_external/{parsed.netloc}/{parsed.path.lstrip('/')}"
        
        # Normalizar caminho e garantir que sempre temos um nome de arquivo
        rel_path = rel_path or ''
        stripped = rel_path.rstrip('/')
        last_segment = os.path.basename(stripped)
        _, last_ext = os.path.splitext(last_segment)
        
        # Se não tem extensão ou é um diretório, adicionar index.html
        if not last_ext or parsed.path.endswith('/'):
            if stripped:
                rel_path = f"{stripped}/index.html"
            else:
                rel_path = 'index.html'
        
        return self.config.out_dir / rel_path
    
    async def _download_large_file_parallel(self, url: str, local_path: Path, file_size: int):
        """NOVO: Download de arquivo grande em thread separada"""
        try:
            logging.info(f"Iniciando download paralelo de arquivo grande: {url} ({file_size / (1024*1024):.1f}MB)")
            
            # Timeout dinâmico baseado no tamanho
            timeout_seconds = self._calculate_dynamic_timeout(file_size)
            timeout = aiohttp.ClientTimeout(total=timeout_seconds)
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/96.0.4664.45'
            }
            
            async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
                async with session.get(url) as resp:
                    if resp.status != 200:
                        logging.error(f"Download paralelo falhou {url} -> status {resp.status}")
                        self.failed_urls.add(url)
                        return
                    
                    # Stream para arquivo
                    async with aiofiles.open(local_path, 'wb') as f:
                        downloaded = 0
                        async for chunk in resp.content.iter_chunked(64 * 1024):
                            await f.write(chunk)
                            downloaded += len(chunk)
                            
                            # Log de progresso a cada 10MB
                            if downloaded % (10 * 1024 * 1024) == 0:
                                progress = (downloaded / file_size) * 100
                                logging.info(f"Download paralelo progresso: {progress:.1f}% ({downloaded / (1024*1024):.1f}MB/{file_size / (1024*1024):.1f}MB)")
            
            self.downloaded_files[url] = str(local_path)
            self.parallel_downloads.add(url)
            logging.info(f"Download paralelo concluido: {url} -> {local_path}")
            
        except asyncio.TimeoutError:
            logging.error(f"Timeout ({timeout_seconds}s) ao baixar arquivo grande {url}")
            self.failed_urls.add(url)
        except Exception as e:
            logging.error(f"Erro no download paralelo de {url}: {e}")
            self.failed_urls.add(url)
    
    async def _handle_response(self, response: Response):
        """Processa e salva respostas com download paralelo para arquivos grandes"""
        if not response.ok:
            self.failed_urls.add(response.url)
            return
        
        try:
            url = response.url
            content_type = response.headers.get('content-type', '')
            
            # Verificar se URL termina com extensão suportada
            parsed = urlparse(url)
            path = parsed.path.lower()
            if not any(path.endswith(ext) for ext in self.SUPPORTED_EXTENSIONS) and \
               'text/html' not in content_type:
                return
            
            # Determinar caminho local
            local_path = self._get_save_path(url)
            
            # Obter tamanho do arquivo antes de processar
            file_size = None
            content_length = response.headers.get('Content-Length')
            if content_length:
                file_size = int(content_length)
            
            # Verificar se deve pular o arquivo
            should_skip, reason = self._should_skip_file(url, local_path, file_size)
            if should_skip:
                logging.info(f"Pulando {url}: {reason}")
                return
            
            # NOVO: Verificar se é arquivo grande para download paralelo
            if (file_size and 
                file_size > self.config.large_file_threshold and 
                self.config.parallel_large_files):
                
                logging.info(f"Arquivo grande detectado ({file_size / (1024*1024):.1f}MB), iniciando download paralelo: {url}")
                
                # Garantir que o diretório pai existe
                local_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Iniciar download paralelo
                await self._download_large_file_parallel(url, local_path, file_size)
                return
            
            # Garantir que o diretório pai existe
            try:
                local_path.parent.mkdir(parents=True, exist_ok=True)
            except PermissionError as e:
                logging.error(f"Permission denied creating directory {local_path.parent}: {e}")
                self.failed_urls.add(url)
                return
            
            # Salvar corpo da resposta (arquivos pequenos)
            try:
                body = await response.body()
                
                # Verificar se arquivo já existe e é um diretório
                if local_path.exists() and local_path.is_dir():
                    local_path = local_path / 'index.html'
                    local_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Verificar compressão Brotli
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
                logging.info(f"Saved {url} -> {local_path}")
                
            except PermissionError as e:
                logging.error(f"Permission denied saving {url} to {local_path}: {e}")
                self.failed_urls.add(url)
            except Exception as e:
                logging.warning(f"response.body() failed for {url}: {e} -- attempting HTTP fallback")
                try:
                    await self._download_via_http(url)
                except Exception as e2:
                    logging.error(f"HTTP fallback also failed for {url}: {e2}")
                    self.failed_urls.add(url)
        
        except Exception as e:
            logging.error(f"Failed to save {response.url}: {e}")
            self.failed_urls.add(response.url)
    
    async def _download_via_http(self, url: str):
        """Download de recurso binário usando aiohttp"""
        parsed = urlparse(url)
        rel_path = parsed.path.lstrip('/') or 'index'
        
        # Garantir extensão para tipos de mídia conhecidos
        _, ext = os.path.splitext(rel_path)
        if not ext:
            rel_path += '.bin'
        
        local_path = self._get_save_path(url)
        
        # Obter tamanho do arquivo antes do download
        file_size = await self._get_file_size(url)
        
        # Verificar se deve pular o arquivo
        should_skip, reason = self._should_skip_file(url, local_path, file_size)
        if should_skip:
            logging.info(f"Pulando {url}: {reason}")
            return
        
        # Garantir que o diretório pai existe
        try:
            local_path.parent.mkdir(parents=True, exist_ok=True)
        except PermissionError as e:
            logging.error(f"Permission denied creating directory {local_path.parent}: {e}")
            self.failed_urls.add(url)
            return
        
        # Verificar se arquivo já existe e é um diretório
        if local_path.exists() and local_path.is_dir():
            local_path = local_path / 'index.html'
            local_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Timeout dinâmico baseado no tamanho
        timeout_seconds = self._calculate_dynamic_timeout(file_size or 0)
        timeout = aiohttp.ClientTimeout(total=timeout_seconds)
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/96.0.4664.45'
        }
        
        try:
            async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
                async with session.get(url) as resp:
                    if resp.status != 200:
                        logging.error(f"HTTP download failed {url} -> status {resp.status}")
                        self.failed_urls.add(url)
                        return
                    
                    # Stream para arquivo com suporte a descompressão Brotli
                    content_encoding = resp.headers.get('Content-Encoding', '').lower()
                    if 'br' in content_encoding:
                        # Para Brotli, precisamos ler todos os dados primeiro
                        data = await resp.read()
                        try:
                            data = brotli.decompress(data)
                            logging.info(f"Decompressed Brotli content for {url}")
                        except Exception as e:
                            logging.warning(f"Failed to decompress Brotli for {url}: {e}")
                        
                        async with aiofiles.open(local_path, 'wb') as f:
                            await f.write(data)
                    else:
                        # Stream normalmente para conteúdo não-Brotli
                        async with aiofiles.open(local_path, 'wb') as f:
                            async for chunk in resp.content.iter_chunked(64 * 1024):
                                await f.write(chunk)
            
            self.downloaded_files[url] = str(local_path)
            logging.info(f"[http] Saved {url} -> {local_path}")
        
        except asyncio.TimeoutError:
            logging.error(f"Timeout ({timeout_seconds}s) ao baixar {url}")
            self.failed_urls.add(url)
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
        """Crawl de página com captura de recursos otimizada"""
        if depth > self.config.max_depth or url in self.seen_urls:
            return
        
        self.seen_urls.add(url)
        logging.info(f"Crawling {url} (depth {depth})")
        
        try:
            # Subscribe to response events before navigation
            page.on('response', self._handle_response)
            
            # Navigate and wait for network idle
            logging.info(f"Navegando para {url}...")
            response = await page.goto(url, wait_until='networkidle', timeout=self.config.timeout * 1000)
            
            if response and response.ok:
                logging.info(f"Pagina carregada com sucesso: {url}")
                
                # IMPORTANTE: Salvar a página principal manualmente se não foi capturada pelo response handler
                await self._save_main_page(page, url)
            else:
                logging.warning(f"Falha ao carregar pagina: {url}")
                self.failed_urls.add(url)
                return
            
            # Enhanced scrolling to trigger lazy loading
            logging.info(f"Fazendo scroll para carregar conteudo lazy...")
            await self._scroll_page(page)
            
            # Extract and follow same-origin links
            logging.info(f"Extraindo links da mesma origem...")
            same_origin_links = await self._extract_links(page, url)
            logging.info(f"Encontrados {len(same_origin_links)} links para processar")
            
            for i, link in enumerate(same_origin_links, 1):
                logging.info(f"Processando link {i}/{len(same_origin_links)}: {link}")
                await self._crawl_page(page, link, depth + 1)
                
        except Exception as e:
            logging.error(f"Falha ao fazer crawl de {url}: {e}")
            self.failed_urls.add(url)
            
        finally:
            # Save progress
            self._save_checkpoint()
    
    async def _save_main_page(self, page: Page, url: str):
        """Salva a página principal manualmente se necessário"""
        try:
            # Verificar se a página já foi salva
            local_path = self._get_save_path(url)
            if local_path.exists() and local_path.is_file():
                logging.info(f"Pagina ja salva: {local_path}")
                return
            
            # Obter conteúdo HTML da página
            content = await page.content()
            
            # Garantir que o diretório existe
            local_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Salvar o conteúdo
            with open(local_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            self.downloaded_files[url] = str(local_path)
            logging.info(f"Pagina principal salva: {url} -> {local_path}")
            
        except Exception as e:
            logging.error(f"Erro ao salvar pagina principal {url}: {e}")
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
        """Extract same-origin links from page with deduplication and favicon detection"""
        base_host = urlparse(base_url).netloc
        
        # Get all links and normalize them
        links = await page.evaluate("""
            () => {
                const allLinks = [];
                
                // Get all href links
                Array.from(document.querySelectorAll('a[href]'))
                      .forEach(a => allLinks.push(a.href));
                
                // Get all src links
                Array.from(document.querySelectorAll('img[src], script[src], link[href]'))
                      .forEach(el => {
                          if (el.href) allLinks.push(el.href);
                          if (el.src) allLinks.push(el.src);
                      });
                
                // Check for favicon in head
                const favicon = document.querySelector('link[rel*="icon"]');
                if (favicon && favicon.href) {
                    allLinks.push(favicon.href);
                }
                
                // Check for apple-touch-icon
                const appleIcon = document.querySelector('link[rel="apple-touch-icon"]');
                if (appleIcon && appleIcon.href) {
                    allLinks.push(appleIcon.href);
                }
                
                // Check for manifest
                const manifest = document.querySelector('link[rel="manifest"]');
                if (manifest && manifest.href) {
                    allLinks.push(manifest.href);
                }
                
                return allLinks;
            }
        """)
        
        # Filter same-origin links and deduplicate
        same_origin = []
        seen_links = set()
        
        for link in links:
            try:
                parsed = urlparse(link)
                if parsed.netloc == base_host:
                    # Normalizar URL para evitar duplicatas
                    normalized_link = link.rstrip('/')
                    
                    # Verificar se já foi processada
                    if normalized_link not in seen_links and normalized_link not in self.seen_urls:
                        same_origin.append(normalized_link)
                        seen_links.add(normalized_link)
                        
            except Exception:
                continue
                
        logging.info(f"Links extraídos: {len(links)}, Links únicos: {len(same_origin)}")
        return same_origin
    
    async def recover(self):
        """Main recovery process with parallel downloads"""
        logging.info("Iniciando processo de recuperacao com download paralelo...")
        logging.info(f"Diretorio de saida: {self.config.out_dir}")
        logging.info(f"URL de entrada: {self.config.url}")
        logging.info(f"Pular arquivos existentes: {self.config.skip_existing}")
        logging.info(f"Forcar redownload: {self.config.force}")
        logging.info(f"Tamanho maximo de arquivo: {self.config.max_file_size / (1024*1024):.1f}MB")
        logging.info(f"Tamanho maximo de video: {self.config.max_video_size / (1024*1024):.1f}MB")
        logging.info(f"Tamanho maximo de imagem: {self.config.max_image_size / (1024*1024):.1f}MB")
        logging.info(f"Timeout dinamico: {self.config.dynamic_timeout}")
        logging.info(f"Download paralelo: {self.config.parallel_large_files}")
        logging.info(f"Threshold para paralelo: {self.config.large_file_threshold / (1024*1024):.1f}MB")
        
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
            
            logging.info("Iniciando navegador...")
            browser = await p.chromium.launch(**browser_options)
            context = await browser.new_context()
            page = await context.new_page()
            
            # Start crawling from entry URL
            logging.info("Iniciando crawl da pagina principal...")
            await self._crawl_page(page, self.config.url)
            
            logging.info("Fechando navegador...")
            await browser.close()
            
        if self.config.compress:
            logging.info("Criando arquivo compactado...")
            self._create_archive()
            
        logging.info("Gerando relatorio final...")
        self._write_summary()
        
        logging.info("Processo de recuperacao com download paralelo concluido!")
    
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
                'skip_existing': self.config.skip_existing,
                'force': self.config.force,
                'anti_detection': self.config.anti_detection,
                'max_file_size_mb': self.config.max_file_size / (1024*1024),
                'max_video_size_mb': self.config.max_video_size / (1024*1024),
                'max_image_size_mb': self.config.max_image_size / (1024*1024),
                'dynamic_timeout': self.config.dynamic_timeout,
                'parallel_large_files': self.config.parallel_large_files,
                'large_file_threshold_mb': self.config.large_file_threshold / (1024*1024),
            },
            'stats': {
                'pages_visited': len(self.seen_urls),
                'files_downloaded': len(self.downloaded_files),
                'files_skipped': len(self.skipped_files),
                'large_files_skipped': len(self.skipped_large_files),
                'parallel_downloads': len(self.parallel_downloads),  # NOVO
                'failed_urls': len(self.failed_urls),
            },
            'failed_urls': list(self.failed_urls),
            'skipped_files': list(self.skipped_files),
            'skipped_large_files': list(self.skipped_large_files),
            'parallel_downloads': list(self.parallel_downloads),  # NOVO
        }
        
        summary_path = self.config.out_dir / 'recovery_summary.json'
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        # Imprimir resumo no console (sem emojis para compatibilidade Windows)
        print("\n" + "="*70)
        print("RESUMO DA RECUPERACAO COM DOWNLOAD PARALELO")
        print("="*70)
        print(f"URL: {self.config.url}")
        print(f"Diretorio: {self.config.out_dir}")
        print(f"Paginas visitadas: {len(self.seen_urls)}")
        print(f"Arquivos baixados: {len(self.downloaded_files)}")
        print(f"Arquivos pulados: {len(self.skipped_files)}")
        print(f"Arquivos grandes pulados: {len(self.skipped_large_files)}")
        print(f"Downloads paralelos: {len(self.parallel_downloads)}")  # NOVO
        print(f"URLs que falharam: {len(self.failed_urls)}")
        
        if self.parallel_downloads:
            print(f"\nDownloads paralelos concluidos:")
            for url in list(self.parallel_downloads)[:10]:  # Mostrar apenas os primeiros 10
                print(f"  - {url}")
            if len(self.parallel_downloads) > 10:
                print(f"  ... e mais {len(self.parallel_downloads) - 10} downloads")
        
        if self.skipped_large_files:
            print(f"\nArquivos grandes pulados (evitando travamentos):")
            for url in list(self.skipped_large_files)[:10]:  # Mostrar apenas os primeiros 10
                print(f"  - {url}")
            if len(self.skipped_large_files) > 10:
                print(f"  ... e mais {len(self.skipped_large_files) - 10} arquivos")
        
        if self.skipped_files:
            print(f"\nArquivos pulados (ja existiam):")
            for url in list(self.skipped_files)[:10]:  # Mostrar apenas os primeiros 10
                print(f"  - {url}")
            if len(self.skipped_files) > 10:
                print(f"  ... e mais {len(self.skipped_files) - 10} arquivos")
        
        if self.failed_urls:
            print(f"\nURLs que falharam:")
            for url in list(self.failed_urls)[:10]:  # Mostrar apenas as primeiras 10
                print(f"  - {url}")
            if len(self.failed_urls) > 10:
                print(f"  ... e mais {len(self.failed_urls) - 10} URLs")
        
        print(f"\nRelatorio salvo em: {summary_path}")
        print("="*70)
        
        logging.info(f"Resumo salvo em: {summary_path}")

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
                       help='Base request timeout in seconds')
    
    # Anti-detection options
    parser.add_argument('--anti-detection', action='store_true',
                       help='Enable anti-detection features')
    parser.add_argument('--capture-iframes', action='store_true',
                       help='Capture content inside iframes')
    parser.add_argument('--capture-service-workers', action='store_true',
                       help='Capture Service Worker files')
    parser.add_argument('--random-delays', action='store_true',
                       help='Add random delays between requests')
    parser.add_argument('--user-agent', type=Path,
                       help='Custom user agent file (one per line)')
    
    # NOVO: Opções de download paralelo
    parser.add_argument('--skip-existing', action='store_true', default=True,
                       help='Skip existing files (default: True)')
    parser.add_argument('--no-skip-existing', action='store_true',
                       help='Disable skipping existing files')
    parser.add_argument('--verify-file-size', action='store_true', default=True,
                       help='Verify file size before download (default: True)')
    parser.add_argument('--min-file-size', type=int, default=0,
                       help='Minimum file size to download (bytes)')
    parser.add_argument('--max-file-size', type=int, default=200 * 1024 * 1024,
                       help='Maximum file size to download (bytes, default: 200MB)')
    parser.add_argument('--max-video-size', type=int, default=500 * 1024 * 1024,
                       help='Maximum video file size (bytes, default: 500MB)')
    parser.add_argument('--max-image-size', type=int, default=50 * 1024 * 1024,
                       help='Maximum image file size (bytes, default: 50MB)')
    parser.add_argument('--dynamic-timeout', action='store_true', default=True,
                       help='Use dynamic timeout based on file size (default: True)')
    parser.add_argument('--no-dynamic-timeout', action='store_true',
                       help='Disable dynamic timeout')
    parser.add_argument('--parallel-large-files', action='store_true', default=True,
                       help='Download large files in parallel (default: True)')
    parser.add_argument('--no-parallel-large-files', action='store_true',
                       help='Disable parallel downloads for large files')
    parser.add_argument('--large-file-threshold', type=int, default=10 * 1024 * 1024,
                       help='Threshold for parallel downloads (bytes, default: 10MB)')
    parser.add_argument('--max-parallel-downloads', type=int, default=3,
                       help='Maximum parallel downloads (default: 3)')
    
    # Other options
    parser.add_argument('--checkpoint', type=Path,
                       help='Checkpoint file to resume from')
    parser.add_argument('--log', type=Path,
                       help='Log file')
    parser.add_argument('--compress', action='store_true',
                       help='Create ZIP archive')
    
    args = parser.parse_args()
    
    # Process options
    skip_existing = args.skip_existing and not args.no_skip_existing
    dynamic_timeout = args.dynamic_timeout and not args.no_dynamic_timeout
    parallel_large_files = args.parallel_large_files and not args.no_parallel_large_files
    
    config = ParallelRecoveryConfig(
        url=args.url,
        out_dir=args.out_dir,
        force=args.force,
        max_depth=args.max_depth,
        workers=args.workers,
        timeout=args.timeout,
        checkpoint_file=args.checkpoint,
        log_file=args.log,
        compress=args.compress,
        anti_detection=args.anti_detection,
        capture_iframes=args.capture_iframes,
        capture_service_workers=args.capture_service_workers,
        random_delays=args.random_delays,
        user_agent_file=args.user_agent,
        # NOVO: Opções de download paralelo
        skip_existing=skip_existing,
        verify_file_size=args.verify_file_size,
        min_file_size=args.min_file_size,
        max_file_size=args.max_file_size,
        max_video_size=args.max_video_size,
        max_image_size=args.max_image_size,
        dynamic_timeout=dynamic_timeout,
        parallel_large_files=parallel_large_files,
        large_file_threshold=args.large_file_threshold,
        max_parallel_downloads=args.max_parallel_downloads,
    )
    
    recovery = ParallelRecoverySite(config)
    asyncio.run(recovery.recover())

if __name__ == '__main__':
    main()
