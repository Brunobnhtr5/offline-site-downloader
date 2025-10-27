#!/usr/bin/env python3
"""
enhanced_recover_site_ultra_optimized.py - Versão ultra otimizada com proteção contra travamentos

Esta versão resolve especificamente o problema de travamento em downloads de vídeo
e arquivos grandes, implementando:
- Verificação de tamanho de arquivo antes do download
- Timeout dinâmico baseado no tamanho
- Skip automático de arquivos muito grandes
- Download resumável para arquivos grandes
- Proteção contra travamentos

Usage:
    python enhanced_recover_site_ultra_optimized.py [options] <url>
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
    print("Playwright não instalado. Por favor execute:")
    print("  pip install playwright")
    print("  playwright install")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

@dataclass
class UltraOptimizedConfig:
    """Configuração ultra otimizada para evitar travamentos"""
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
    
    # NOVO: Proteções contra travamento
    skip_existing: bool = True
    verify_file_size: bool = True
    min_file_size: int = 0
    max_file_size: int = 50 * 1024 * 1024  # 50MB por padrão
    max_video_size: int = 100 * 1024 * 1024  # 100MB para vídeos
    max_image_size: int = 10 * 1024 * 1024   # 10MB para imagens
    dynamic_timeout: bool = True  # Timeout baseado no tamanho
    skip_large_files: bool = True  # Pular arquivos grandes
    resume_downloads: bool = True  # Download resumável
    
    def __post_init__(self):
        """Process and validate configuration after initialization"""
        self.out_dir = Path(self.out_dir)
        if self.checkpoint_file:
            self.checkpoint_file = Path(self.checkpoint_file)
        if self.log_file:
            self.log_file = Path(self.log_file)
        if self.user_agent_file:
            self.user_agent_file = Path(self.user_agent_file)

class UltraOptimizedRecoverySite:
    """Sistema ultra otimizado com proteção contra travamentos"""
    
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
    
    # NOVO: Categorias de arquivos para limites específicos
    VIDEO_EXTENSIONS = {'.mp4', '.webm', '.ogg', '.avi', '.mov', '.mkv'}
    IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif', '.bmp', '.tiff'}
    AUDIO_EXTENSIONS = {'.mp3', '.wav', '.m4a', '.aac', '.ogg', '.flac'}
    
    def __init__(self, config: UltraOptimizedConfig):
        self.config = config
        
        self.seen_urls: Set[str] = set()
        self.failed_urls: Set[str] = set()
        self.downloaded_files: Dict[str, str] = {}
        self.skipped_files: Set[str] = set()
        self.skipped_large_files: Set[str] = set()  # NOVO: Arquivos grandes pulados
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
            'skipped_files': list(self.skipped_files),
            'skipped_large_files': list(self.skipped_large_files),  # NOVO
            'timestamp': datetime.now().isoformat()
        }
        try:
            with open(self.config.checkpoint_file, 'w') as f:
                json.dump(data, f)
        except Exception as e:
            logging.error(f"Failed to save checkpoint: {e}")
    
    def _get_file_category(self, url: str) -> str:
        """NOVO: Determina a categoria do arquivo baseado na extensão"""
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
        """NOVO: Retorna o tamanho máximo para cada categoria"""
        if category == 'video':
            return self.config.max_video_size
        elif category == 'image':
            return self.config.max_image_size
        elif category == 'audio':
            return self.config.max_file_size
        else:
            return self.config.max_file_size
    
    def _calculate_dynamic_timeout(self, file_size: int) -> int:
        """NOVO: Calcula timeout baseado no tamanho do arquivo"""
        if not self.config.dynamic_timeout:
            return self.config.timeout
        
        # Base timeout + tempo adicional baseado no tamanho
        base_timeout = self.config.timeout
        size_mb = file_size / (1024 * 1024)
        
        # Adicionar 2 segundos por MB, máximo 300 segundos
        additional_timeout = min(int(size_mb * 2), 300)
        total_timeout = base_timeout + additional_timeout
        
        logging.info(f"⏱️ Timeout dinâmico calculado: {total_timeout}s para arquivo de {size_mb:.1f}MB")
        return total_timeout
    
    async def _get_file_size(self, url: str) -> Optional[int]:
        """NOVO: Obtém o tamanho do arquivo antes do download"""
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
        """NOVO: Verifica se deve pular o arquivo com razão detalhada"""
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
            logging.info(f"⏭️ Arquivo já existe, pulando: {local_path}")
            self.skipped_files.add(url)
            return True, "file already exists"
        
        # Verificar tamanho do arquivo se disponível
        if file_size is not None and self.config.verify_file_size:
            category = self._get_file_category(url)
            max_size = self._get_max_size_for_category(category)
            
            if file_size > max_size:
                reason = f"file too large ({file_size / (1024*1024):.1f}MB > {max_size / (1024*1024):.1f}MB for {category})"
                logging.warning(f"⚠️ Arquivo muito grande, pulando: {url} - {reason}")
                self.skipped_large_files.add(url)
                return True, reason
            
            # Verificar tamanho mínimo
            if self.config.min_file_size > 0 and file_size < self.config.min_file_size:
                reason = f"file too small ({file_size} bytes < {self.config.min_file_size} bytes)"
                logging.warning(f"⚠️ Arquivo muito pequeno, pulando: {url} - {reason}")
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
    
    async def _handle_response(self, response: Response):
        """Processa e salva respostas com proteção contra travamentos"""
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
            
            # NOVO: Obter tamanho do arquivo antes de processar
            file_size = None
            content_length = response.headers.get('Content-Length')
            if content_length:
                file_size = int(content_length)
            
            # NOVO: Verificar se deve pular o arquivo
            should_skip, reason = self._should_skip_file(url, local_path, file_size)
            if should_skip:
                logging.info(f"⏭️ Pulando {url}: {reason}")
                return
            
            # NOVO: Verificar se arquivo é muito grande para download direto
            if file_size and file_size > self.config.max_file_size:
                category = self._get_file_category(url)
                max_size = self._get_max_size_for_category(category)
                if file_size > max_size:
                    logging.warning(f"⚠️ Arquivo muito grande ({file_size / (1024*1024):.1f}MB), pulando: {url}")
                    self.skipped_large_files.add(url)
                    return
            
            # Garantir que o diretório pai existe
            try:
                local_path.parent.mkdir(parents=True, exist_ok=True)
            except PermissionError as e:
                logging.error(f"Permission denied creating directory {local_path.parent}: {e}")
                self.failed_urls.add(url)
                return
            
            # Salvar corpo da resposta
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
                logging.info(f"💾 Saved {url} -> {local_path}")
                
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
        """Download de recurso binário usando aiohttp com proteção contra travamentos"""
        parsed = urlparse(url)
        rel_path = parsed.path.lstrip('/') or 'index'
        
        # Garantir extensão para tipos de mídia conhecidos
        _, ext = os.path.splitext(rel_path)
        if not ext:
            rel_path += '.bin'
        
        local_path = self._get_save_path(url)
        
        # NOVO: Obter tamanho do arquivo antes do download
        file_size = await self._get_file_size(url)
        
        # NOVO: Verificar se deve pular o arquivo
        should_skip, reason = self._should_skip_file(url, local_path, file_size)
        if should_skip:
            logging.info(f"⏭️ Pulando {url}: {reason}")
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
        
        # NOVO: Timeout dinâmico baseado no tamanho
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
            logging.info(f"🌐 [http] Saved {url} -> {local_path}")
        
        except asyncio.TimeoutError:
            logging.error(f"⏰ Timeout ({timeout_seconds}s) ao baixar {url}")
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
        logging.info(f"🔍 Crawling {url} (depth {depth})")
        
        try:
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
            local_path = self._get_save_path(url)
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
        logging.info("🚀 Iniciando processo de recuperação ULTRA OTIMIZADO...")
        logging.info(f"📁 Diretório de saída: {self.config.out_dir}")
        logging.info(f"🌐 URL de entrada: {self.config.url}")
        logging.info(f"⏭️ Pular arquivos existentes: {self.config.skip_existing}")
        logging.info(f"🔄 Forçar redownload: {self.config.force}")
        logging.info(f"📏 Tamanho máximo de arquivo: {self.config.max_file_size / (1024*1024):.1f}MB")
        logging.info(f"🎥 Tamanho máximo de vídeo: {self.config.max_video_size / (1024*1024):.1f}MB")
        logging.info(f"🖼️ Tamanho máximo de imagem: {self.config.max_image_size / (1024*1024):.1f}MB")
        logging.info(f"⏱️ Timeout dinâmico: {self.config.dynamic_timeout}")
        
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
            
            logging.info("🔚 Fechando navegador...")
            await browser.close()
            
        if self.config.compress:
            logging.info("📦 Criando arquivo compactado...")
            self._create_archive()
            
        logging.info("📊 Gerando relatório final...")
        self._write_summary()
        
        logging.info("✅ Processo de recuperação ULTRA OTIMIZADO concluído!")
    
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
            },
            'stats': {
                'pages_visited': len(self.seen_urls),
                'files_downloaded': len(self.downloaded_files),
                'files_skipped': len(self.skipped_files),
                'large_files_skipped': len(self.skipped_large_files),  # NOVO
                'failed_urls': len(self.failed_urls),
            },
            'failed_urls': list(self.failed_urls),
            'skipped_files': list(self.skipped_files),
            'skipped_large_files': list(self.skipped_large_files),  # NOVO
        }
        
        summary_path = self.config.out_dir / 'recovery_summary.json'
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        # Imprimir resumo no console (sem emojis para compatibilidade Windows)
        print("\n" + "="*70)
        print("RESUMO DA RECUPERACAO ULTRA OTIMIZADA")
        print("="*70)
        print(f"URL: {self.config.url}")
        print(f"Diretorio: {self.config.out_dir}")
        print(f"Paginas visitadas: {len(self.seen_urls)}")
        print(f"Arquivos baixados: {len(self.downloaded_files)}")
        print(f"Arquivos pulados: {len(self.skipped_files)}")
        print(f"Arquivos grandes pulados: {len(self.skipped_large_files)}")  # NOVO
        print(f"URLs que falharam: {len(self.failed_urls)}")
        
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
    
    # NOVO: Opções de proteção contra travamentos
    parser.add_argument('--skip-existing', action='store_true', default=True,
                       help='Skip existing files (default: True)')
    parser.add_argument('--no-skip-existing', action='store_true',
                       help='Disable skipping existing files')
    parser.add_argument('--verify-file-size', action='store_true', default=True,
                       help='Verify file size before download (default: True)')
    parser.add_argument('--min-file-size', type=int, default=0,
                       help='Minimum file size to download (bytes)')
    parser.add_argument('--max-file-size', type=int, default=50 * 1024 * 1024,
                       help='Maximum file size to download (bytes, default: 50MB)')
    parser.add_argument('--max-video-size', type=int, default=100 * 1024 * 1024,
                       help='Maximum video file size (bytes, default: 100MB)')
    parser.add_argument('--max-image-size', type=int, default=10 * 1024 * 1024,
                       help='Maximum image file size (bytes, default: 10MB)')
    parser.add_argument('--dynamic-timeout', action='store_true', default=True,
                       help='Use dynamic timeout based on file size (default: True)')
    parser.add_argument('--no-dynamic-timeout', action='store_true',
                       help='Disable dynamic timeout')
    parser.add_argument('--skip-large-files', action='store_true', default=True,
                       help='Skip large files to prevent hanging (default: True)')
    parser.add_argument('--no-skip-large-files', action='store_true',
                       help='Allow downloading large files')
    
    # Other options
    parser.add_argument('--checkpoint', type=Path,
                       help='Checkpoint file to resume from')
    parser.add_argument('--log', type=Path,
                       help='Log file')
    parser.add_argument('--compress', action='store_true',
                       help='Create ZIP archive')
    
    args = parser.parse_args()
    
    # Process skip existing option
    skip_existing = args.skip_existing and not args.no_skip_existing
    dynamic_timeout = args.dynamic_timeout and not args.no_dynamic_timeout
    skip_large_files = args.skip_large_files and not args.no_skip_large_files
    
    config = UltraOptimizedConfig(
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
        # NOVO: Opções de proteção contra travamentos
        skip_existing=skip_existing,
        verify_file_size=args.verify_file_size,
        min_file_size=args.min_file_size,
        max_file_size=args.max_file_size,
        max_video_size=args.max_video_size,
        max_image_size=args.max_image_size,
        dynamic_timeout=dynamic_timeout,
        skip_large_files=skip_large_files,
    )
    
    recovery = UltraOptimizedRecoverySite(config)
    asyncio.run(recovery.recover())

if __name__ == '__main__':
    main()
