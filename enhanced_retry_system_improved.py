#!/usr/bin/env python3
"""
enhanced_retry_system_improved.py - Sistema de retry melhorado com múltiplas estratégias

Este sistema implementa estratégias inteligentes de retry para URLs que falharam:
- Retry com diferentes User-Agents
- Retry com diferentes headers
- Retry com Playwright (para conteúdo dinâmico)
- Retry com Selenium (fallback)
- Retry com Brotli decompression
- Análise de padrões de falha
- Logs detalhados de tentativas

Usage:
    python enhanced_retry_system_improved.py [options] --input FAILED_URLS_FILE --out-dir OUTPUT_DIR
"""

import argparse
import asyncio
import json
import logging
import os
import random
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse
import aiohttp
import aiofiles
import brotli

try:
    from playwright.async_api import async_playwright, Browser, Page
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
class RetryConfig:
    """Configuração para sistema de retry melhorado"""
    input_file: Path
    out_dir: Path
    max_concurrent: int = 5
    max_retries: int = 3
    timeout: int = 30
    log_file: Optional[Path] = None
    
    # Estratégias de retry
    use_playwright: bool = True
    use_selenium: bool = False  # Fallback se Playwright falhar
    use_brotli: bool = True
    use_different_agents: bool = True
    use_different_headers: bool = True
    
    # User agents para rotação
    user_agents: List[str] = None
    
    def __post_init__(self):
        if self.user_agents is None:
            self.user_agents = [
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/96.0.4664.45 Safari/537.36',
                'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/96.0.4664.45 Safari/537.36',
                'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/96.0.4664.45 Safari/537.36',
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:94.0) Gecko/20100101 Firefox/94.0',
                'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:94.0) Gecko/20100101 Firefox/94.0',
                'Mozilla/5.0 (X11; Linux x86_64; rv:94.0) Gecko/20100101 Firefox/94.0',
                'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.1 Safari/605.1.15',
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/96.0.1054.29'
            ]

class ImprovedRetrySystem:
    """Sistema de retry melhorado com múltiplas estratégias"""
    
    def __init__(self, config: RetryConfig):
        self.config = config
        self.failed_urls: List[str] = []
        self.retry_results: Dict[str, Dict] = {}
        self.successful_retries: Set[str] = set()
        self.failed_retries: Set[str] = set()
        
        # Estatísticas
        self.stats = {
            'total_urls': 0,
            'successful_retries': 0,
            'failed_retries': 0,
            'playwright_success': 0,
            'aiohttp_success': 0,
            'brotli_success': 0,
            'different_agent_success': 0,
            'different_headers_success': 0,
        }
        
        # Setup logging
        if config.log_file:
            file_handler = logging.FileHandler(config.log_file, encoding='utf-8')
            file_handler.setFormatter(
                logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            )
            logging.getLogger().addHandler(file_handler)
    
    def load_failed_urls(self):
        """Carrega URLs que falharam do arquivo de entrada"""
        try:
            if self.config.input_file.exists():
                with open(self.config.input_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    
                # Extrair URLs falhadas de diferentes formatos
                if isinstance(data, dict):
                    if 'failed_urls' in data:
                        self.failed_urls = data['failed_urls']
                    elif 'urls' in data:
                        self.failed_urls = data['urls']
                    else:
                        # Assumir que as chaves são URLs
                        self.failed_urls = list(data.keys())
                elif isinstance(data, list):
                    self.failed_urls = data
                else:
                    logging.error(f"Formato de arquivo não suportado: {self.config.input_file}")
                    return False
                
                self.stats['total_urls'] = len(self.failed_urls)
                logging.info(f"Carregadas {len(self.failed_urls)} URLs que falharam")
                return True
            else:
                logging.error(f"Arquivo de entrada não encontrado: {self.config.input_file}")
                return False
        except Exception as e:
            logging.error(f"Erro ao carregar URLs falhadas: {e}")
            return False
    
    async def _retry_with_aiohttp(self, url: str, attempt: int) -> Tuple[bool, str, Optional[bytes]]:
        """Retry usando aiohttp com diferentes estratégias"""
        try:
            # Escolher User-Agent aleatório
            user_agent = random.choice(self.config.user_agents) if self.config.use_different_agents else self.config.user_agents[0]
            
            # Headers diferentes para diferentes tentativas
            headers = {
                'User-Agent': user_agent,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
            }
            
            # Headers adicionais para tentativas posteriores
            if attempt > 1 and self.config.use_different_headers:
                headers.update({
                    'Cache-Control': 'no-cache',
                    'Pragma': 'no-cache',
                    'Sec-Fetch-Dest': 'document',
                    'Sec-Fetch-Mode': 'navigate',
                    'Sec-Fetch-Site': 'none',
                })
            
            timeout = aiohttp.ClientTimeout(total=self.config.timeout)
            
            async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        content = await resp.read()
                        
                        # Tentar decompressão Brotli se necessário
                        if self.config.use_brotli and resp.headers.get('Content-Encoding') == 'br':
                            try:
                                content = brotli.decompress(content)
                                logging.info(f"Brotli decompression successful for {url}")
                                self.stats['brotli_success'] += 1
                            except Exception as e:
                                logging.warning(f"Brotli decompression failed for {url}: {e}")
                        
                        return True, f"Success with aiohttp (attempt {attempt})", content
                    else:
                        return False, f"HTTP {resp.status} (attempt {attempt})", None
                        
        except asyncio.TimeoutError:
            return False, f"Timeout after {self.config.timeout}s (attempt {attempt})", None
        except Exception as e:
            return False, f"Error: {str(e)} (attempt {attempt})", None
    
    async def _retry_with_playwright(self, url: str, attempt: int) -> Tuple[bool, str, Optional[bytes]]:
        """Retry usando Playwright para conteúdo dinâmico"""
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context(
                    user_agent=random.choice(self.config.user_agents) if self.config.use_different_agents else self.config.user_agents[0]
                )
                page = await context.new_page()
                
                # Navegar para a URL
                response = await page.goto(url, wait_until='networkidle', timeout=self.config.timeout * 1000)
                
                if response and response.ok:
                    # Obter conteúdo da página
                    content = await page.content()
                    content_bytes = content.encode('utf-8')
                    
                    await browser.close()
                    return True, f"Success with Playwright (attempt {attempt})", content_bytes
                else:
                    await browser.close()
                    return False, f"Playwright failed: {response.status if response else 'No response'} (attempt {attempt})", None
                    
        except Exception as e:
            return False, f"Playwright error: {str(e)} (attempt {attempt})", None
    
    async def _save_content(self, url: str, content: bytes, method: str) -> bool:
        """Salva conteúdo baixado"""
        try:
            parsed = urlparse(url)
            base_domain = urlparse(self.config.out_dir).netloc if hasattr(self.config.out_dir, 'netloc') else 'unknown'
            
            # Determinar caminho de salvamento
            if parsed.netloc == base_domain:
                rel_path = parsed.path.lstrip('/')
            else:
                rel_path = f"_external/{parsed.netloc}/{parsed.path.lstrip('/')}"
            
            # Garantir que temos um nome de arquivo
            if not rel_path or rel_path.endswith('/'):
                rel_path = f"{rel_path.rstrip('/')}/index.html"
            
            local_path = self.config.out_dir / rel_path
            local_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Salvar conteúdo
            async with aiofiles.open(local_path, 'wb') as f:
                await f.write(content)
            
            logging.info(f"Content saved: {url} -> {local_path} (method: {method})")
            return True
            
        except Exception as e:
            logging.error(f"Error saving content for {url}: {e}")
            return False
    
    async def retry_url(self, url: str) -> Dict:
        """Tenta recuperar uma URL usando múltiplas estratégias"""
        result = {
            'url': url,
            'success': False,
            'method': None,
            'attempts': [],
            'final_error': None,
            'content_saved': False
        }
        
        logging.info(f"Retrying URL: {url}")
        
        for attempt in range(1, self.config.max_retries + 1):
            logging.info(f"Attempt {attempt}/{self.config.max_retries} for {url}")
            
            # Tentar com aiohttp primeiro
            success, message, content = await self._retry_with_aiohttp(url, attempt)
            result['attempts'].append({
                'attempt': attempt,
                'method': 'aiohttp',
                'success': success,
                'message': message
            })
            
            if success and content:
                result['success'] = True
                result['method'] = 'aiohttp'
                result['final_error'] = None
                
                # Salvar conteúdo
                if await self._save_content(url, content, 'aiohttp'):
                    result['content_saved'] = True
                    self.stats['aiohttp_success'] += 1
                
                break
            
            # Se aiohttp falhou e temos Playwright habilitado, tentar com Playwright
            if not success and self.config.use_playwright and attempt <= 2:
                logging.info(f"Trying Playwright for {url} (attempt {attempt})")
                success, message, content = await self._retry_with_playwright(url, attempt)
                result['attempts'].append({
                    'attempt': attempt,
                    'method': 'playwright',
                    'success': success,
                    'message': message
                })
                
                if success and content:
                    result['success'] = True
                    result['method'] = 'playwright'
                    result['final_error'] = None
                    
                    # Salvar conteúdo
                    if await self._save_content(url, content, 'playwright'):
                        result['content_saved'] = True
                        self.stats['playwright_success'] += 1
                    
                    break
            
            # Delay entre tentativas
            if attempt < self.config.max_retries:
                delay = random.uniform(1, 3)
                logging.info(f"Waiting {delay:.1f}s before next attempt...")
                await asyncio.sleep(delay)
        
        if not result['success']:
            result['final_error'] = result['attempts'][-1]['message'] if result['attempts'] else 'No attempts made'
            logging.warning(f"All retry attempts failed for {url}: {result['final_error']}")
        
        return result
    
    async def retry_all(self):
        """Executa retry para todas as URLs que falharam"""
        if not self.load_failed_urls():
            return False
        
        logging.info(f"Starting retry process for {len(self.failed_urls)} URLs")
        logging.info(f"Max concurrent: {self.config.max_concurrent}")
        logging.info(f"Max retries per URL: {self.config.max_retries}")
        
        # Criar semáforo para limitar downloads concorrentes
        semaphore = asyncio.Semaphore(self.config.max_concurrent)
        
        async def retry_with_semaphore(url: str):
            async with semaphore:
                return await self.retry_url(url)
        
        # Executar retries concorrentes
        tasks = [retry_with_semaphore(url) for url in self.failed_urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Processar resultados
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logging.error(f"Exception during retry of {self.failed_urls[i]}: {result}")
                self.failed_retries.add(self.failed_urls[i])
            else:
                self.retry_results[self.failed_urls[i]] = result
                if result['success']:
                    self.successful_retries.add(self.failed_urls[i])
                    self.stats['successful_retries'] += 1
                else:
                    self.failed_retries.add(self.failed_urls[i])
                    self.stats['failed_retries'] += 1
        
        # Gerar relatório
        self._write_report()
        
        logging.info("Retry process completed")
        return True
    
    def _write_report(self):
        """Escreve relatório detalhado dos retries"""
        report = {
            'timestamp': datetime.now().isoformat(),
            'config': {
                'input_file': str(self.config.input_file),
                'out_dir': str(self.config.out_dir),
                'max_concurrent': self.config.max_concurrent,
                'max_retries': self.config.max_retries,
                'timeout': self.config.timeout,
                'use_playwright': self.config.use_playwright,
                'use_brotli': self.config.use_brotli,
                'use_different_agents': self.config.use_different_agents,
            },
            'stats': self.stats,
            'results': self.retry_results,
            'successful_urls': list(self.successful_retries),
            'failed_urls': list(self.failed_retries),
        }
        
        report_path = self.config.out_dir / 'retry_report.json'
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        # Imprimir resumo no console
        print("\n" + "="*70)
        print("RELATORIO DO SISTEMA DE RETRY MELHORADO")
        print("="*70)
        print(f"URLs processadas: {self.stats['total_urls']}")
        print(f"Retries bem-sucedidos: {self.stats['successful_retries']}")
        print(f"Retries falharam: {self.stats['failed_retries']}")
        print(f"Taxa de sucesso: {(self.stats['successful_retries'] / self.stats['total_urls'] * 100):.1f}%")
        print(f"Sucessos com aiohttp: {self.stats['aiohttp_success']}")
        print(f"Sucessos com Playwright: {self.stats['playwright_success']}")
        print(f"Sucessos com Brotli: {self.stats['brotli_success']}")
        print(f"Sucessos com User-Agent diferente: {self.stats['different_agent_success']}")
        print(f"Sucessos com headers diferentes: {self.stats['different_headers_success']}")
        
        if self.successful_retries:
            print(f"\nURLs recuperadas com sucesso:")
            for url in list(self.successful_retries)[:10]:
                print(f"  - {url}")
            if len(self.successful_retries) > 10:
                print(f"  ... e mais {len(self.successful_retries) - 10} URLs")
        
        if self.failed_retries:
            print(f"\nURLs que ainda falharam:")
            for url in list(self.failed_retries)[:10]:
                print(f"  - {url}")
            if len(self.failed_retries) > 10:
                print(f"  ... e mais {len(self.failed_retries) - 10} URLs")
        
        print(f"\nRelatorio salvo em: {report_path}")
        print("="*70)
        
        logging.info(f"Relatorio salvo em: {report_path}")

def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('--input', type=Path, required=True,
                       help='Arquivo JSON com URLs que falharam')
    parser.add_argument('--out-dir', type=Path, required=True,
                       help='Diretorio de saida para arquivos recuperados')
    parser.add_argument('--max-concurrent', type=int, default=5,
                       help='Numero maximo de downloads concorrentes')
    parser.add_argument('--max-retries', type=int, default=3,
                       help='Numero maximo de tentativas por URL')
    parser.add_argument('--timeout', type=int, default=30,
                       help='Timeout para cada tentativa (segundos)')
    
    # Estrategias de retry
    parser.add_argument('--use-playwright', action='store_true', default=True,
                       help='Usar Playwright para retry (default: True)')
    parser.add_argument('--no-playwright', action='store_true',
                       help='Desabilitar Playwright')
    parser.add_argument('--use-brotli', action='store_true', default=True,
                       help='Tentar decompressao Brotli (default: True)')
    parser.add_argument('--no-brotli', action='store_true',
                       help='Desabilitar decompressao Brotli')
    parser.add_argument('--use-different-agents', action='store_true', default=True,
                       help='Usar diferentes User-Agents (default: True)')
    parser.add_argument('--no-different-agents', action='store_true',
                       help='Desabilitar diferentes User-Agents')
    parser.add_argument('--use-different-headers', action='store_true', default=True,
                       help='Usar diferentes headers (default: True)')
    parser.add_argument('--no-different-headers', action='store_true',
                       help='Desabilitar diferentes headers')
    
    # Outras opcoes
    parser.add_argument('--log', type=Path,
                       help='Arquivo de log')
    
    args = parser.parse_args()
    
    # Processar opcoes
    use_playwright = args.use_playwright and not args.no_playwright
    use_brotli = args.use_brotli and not args.no_brotli
    use_different_agents = args.use_different_agents and not args.no_different_agents
    use_different_headers = args.use_different_headers and not args.no_different_headers
    
    config = RetryConfig(
        input_file=args.input,
        out_dir=args.out_dir,
        max_concurrent=args.max_concurrent,
        max_retries=args.max_retries,
        timeout=args.timeout,
        log_file=args.log,
        use_playwright=use_playwright,
        use_brotli=use_brotli,
        use_different_agents=use_different_agents,
        use_different_headers=use_different_headers,
    )
    
    retry_system = ImprovedRetrySystem(config)
    asyncio.run(retry_system.retry_all())

if __name__ == '__main__':
    main()
