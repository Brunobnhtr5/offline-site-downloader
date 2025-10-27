#!/usr/bin/env python3
"""
download_missing_files.py - Script para baixar arquivos que faltaram

Este script identifica e baixa arquivos que não foram capturados pelo sistema principal:
1. Favicon.svg
2. Arquivos com erro 403
3. Recursos dinâmicos não detectados
4. Arquivos de manifesto

Usage:
    python download_missing_files.py --root downloaded_site/downloaded --site-base https://kprverse.com/
"""

import os
import sys
import logging
import argparse
import asyncio
import aiohttp
import aiofiles
from pathlib import Path
from urllib.parse import urljoin, urlparse
from typing import List, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class MissingFilesDownloader:
    def __init__(self, root_dir: Path, site_base: str):
        self.root_dir = root_dir
        self.site_base = site_base
        self.session = None
        self.downloaded_files = set()
        self.failed_files = set()
        
    async def __aenter__(self):
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30),
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
        )
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    def get_missing_files(self) -> List[str]:
        """Identificar arquivos que provavelmente faltam"""
        missing_files = []
        
        # Favicon padrão
        favicon_url = urljoin(self.site_base, '/favicon.svg')
        favicon_path = self.root_dir / 'favicon.svg'
        if not favicon_path.exists():
            missing_files.append(favicon_url)
            logging.info(f"Favicon não encontrado: {favicon_path}")
        
        # Favicon.ico
        favicon_ico_url = urljoin(self.site_base, '/favicon.ico')
        favicon_ico_path = self.root_dir / 'favicon.ico'
        if not favicon_ico_path.exists():
            missing_files.append(favicon_ico_url)
            logging.info(f"Favicon.ico não encontrado: {favicon_ico_path}")
        
        # Apple touch icon
        apple_icon_url = urljoin(self.site_base, '/apple-touch-icon.png')
        apple_icon_path = self.root_dir / 'apple-touch-icon.png'
        if not apple_icon_path.exists():
            missing_files.append(apple_icon_url)
            logging.info(f"Apple touch icon não encontrado: {apple_icon_path}")
        
        # Manifest
        manifest_url = urljoin(self.site_base, '/manifest.json')
        manifest_path = self.root_dir / 'manifest.json'
        if not manifest_path.exists():
            missing_files.append(manifest_url)
            logging.info(f"Manifest não encontrado: {manifest_path}")
        
        # Robots.txt
        robots_url = urljoin(self.site_base, '/robots.txt')
        robots_path = self.root_dir / 'robots.txt'
        if not robots_path.exists():
            missing_files.append(robots_url)
            logging.info(f"Robots.txt não encontrado: {robots_path}")
        
        # Sitemap.xml
        sitemap_url = urljoin(self.site_base, '/sitemap.xml')
        sitemap_path = self.root_dir / 'sitemap.xml'
        if not sitemap_path.exists():
            missing_files.append(sitemap_url)
            logging.info(f"Sitemap.xml não encontrado: {sitemap_path}")
        
        return missing_files
    
    async def download_file(self, url: str) -> bool:
        """Baixar um arquivo individual"""
        try:
            logging.info(f"Baixando: {url}")
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    # Determinar caminho local
                    parsed_url = urlparse(url)
                    path_parts = parsed_url.path.strip('/').split('/')
                    
                    if path_parts == [''] or path_parts == []:
                        # Arquivo na raiz
                        local_path = self.root_dir / parsed_url.path.lstrip('/')
                    else:
                        # Arquivo em subdiretório
                        local_path = self.root_dir / parsed_url.path.lstrip('/')
                    
                    # Criar diretório se necessário
                    local_path.parent.mkdir(parents=True, exist_ok=True)
                    
                    # Baixar conteúdo
                    content = await response.read()
                    
                    # Salvar arquivo
                    async with aiofiles.open(local_path, 'wb') as f:
                        await f.write(content)
                    
                    logging.info(f"✅ Baixado: {url} -> {local_path}")
                    self.downloaded_files.add(url)
                    return True
                    
                elif response.status == 404:
                    logging.warning(f"⚠️ Arquivo não encontrado: {url}")
                    return False
                else:
                    logging.error(f"❌ Erro HTTP {response.status}: {url}")
                    self.failed_files.add(url)
                    return False
                    
        except Exception as e:
            logging.error(f"❌ Erro ao baixar {url}: {e}")
            self.failed_files.add(url)
            return False
    
    async def download_all_missing(self):
        """Baixar todos os arquivos faltantes"""
        missing_files = self.get_missing_files()
        
        if not missing_files:
            logging.info("✅ Nenhum arquivo faltante identificado!")
            return True
        
        logging.info(f"📋 Encontrados {len(missing_files)} arquivos faltantes")
        
        # Baixar arquivos em paralelo
        tasks = [self.download_file(url) for url in missing_files]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Contar sucessos
        success_count = sum(1 for result in results if result is True)
        
        logging.info(f"\n{'='*50}")
        logging.info(f"RESULTADO DO DOWNLOAD:")
        logging.info(f"✅ Sucessos: {success_count}")
        logging.info(f"❌ Falhas: {len(missing_files) - success_count}")
        logging.info(f"📁 Total: {len(missing_files)}")
        
        if self.downloaded_files:
            logging.info(f"\n📥 ARQUIVOS BAIXADOS:")
            for url in self.downloaded_files:
                logging.info(f"  - {url}")
        
        if self.failed_files:
            logging.info(f"\n❌ ARQUIVOS COM FALHA:")
            for url in self.failed_files:
                logging.info(f"  - {url}")
        
        return success_count > 0

async def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('--root', type=Path, required=True,
                       help='Diretório raiz do site baixado')
    parser.add_argument('--site-base', type=str, default='https://kprverse.com/',
                       help='URL base do site original')
    
    args = parser.parse_args()
    
    root_dir = args.root
    site_base = args.site_base
    
    if not root_dir.exists():
        logging.error(f"❌ Diretório não encontrado: {root_dir}")
        sys.exit(1)
    
    logging.info(f"🔍 Analisando arquivos faltantes em: {root_dir}")
    logging.info(f"🌐 Site base: {site_base}")
    
    async with MissingFilesDownloader(root_dir, site_base) as downloader:
        success = await downloader.download_all_missing()
        
        if success:
            logging.info("🎉 Download de arquivos faltantes concluído!")
            logging.info("🌐 Agora você pode testar o site:")
            logging.info(f"   python local_server_offline.py --root {root_dir} --port 8000")
        else:
            logging.error("❌ Falha no download de arquivos faltantes")
        
        return success

if __name__ == '__main__':
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
