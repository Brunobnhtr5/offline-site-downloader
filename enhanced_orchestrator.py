#!/usr/bin/env python3
"""
enhanced_orchestrator.py - Orquestrador melhorado baseado no download_and_setup_site.py

Este script combina as melhores práticas dos arquivos antigos que funcionavam:
- Gerenciamento de etapas sequenciais com checkpointing
- Múltiplas estratégias de retry e fallback
- Análise de dependências externas
- Suporte a Brotli decompression
- Monitoramento de progresso em tempo real

Usage:
    python enhanced_orchestrator.py --url https://kprverse.com/ --out-dir downloaded_site
"""

import os
import sys
import json
import logging
import subprocess
import threading
import asyncio
import aiohttp
import brotli
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse, urljoin
from dataclasses import dataclass, field

try:
    from playwright.async_api import async_playwright, Browser, Page
except ImportError:
    print("Playwright não instalado. Por favor execute:")
    print("  pip install playwright")
    print("  playwright install")
    sys.exit(1)

@dataclass
class DownloadStep:
    """Representa uma etapa do processo de download"""
    name: str
    script: str
    args: List[str] = field(default_factory=list)
    is_async: bool = False
    timeout: int = 600  # 10 minutos default
    inactivity_timeout: int = 120  # 2 minutos sem output
    success: bool = False
    error: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None

class EnhancedOrchestrator:
    """Orquestrador melhorado baseado no download_and_setup_site.py"""
    
    def __init__(self, url: str, output_dir: str, resume: bool = False):
        self.url = url
        self.output_dir = Path(output_dir)
        self.resume = resume
        self.failed_downloads = []
        self.checkpoint_file = self.output_dir / 'download_checkpoint.json'
        self.status = {}
        
        # Configuração de diretórios
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.blob_dir = self.output_dir / "blobs"
        self.blob_dir.mkdir(exist_ok=True)
        self.cache_dir = self.output_dir / "story_cache"
        self.cache_dir.mkdir(exist_ok=True)
        
        # Configuração de logging
        self.log_file = self.output_dir / 'orchestrator.log'
        self.setup_logging()
        
        # Carrega checkpoint se existir
        if resume:
            self.load_checkpoint()
        
        # Define etapas do processo
        self.initial_steps = self._define_initial_steps()
        self.final_steps = self._define_final_steps()
        
    def setup_logging(self):
        """Configura o sistema de logging"""
        # Remove handlers existentes
        for handler in logging.root.handlers[:]:
            logging.root.removeHandler(handler)

        # Configura formato do log
        log_format = '[%(levelname)s] %(asctime)s - %(message)s'
        date_format = '%Y-%m-%d %H:%M:%S'

        # Configura logger
        logging.basicConfig(
            level=logging.INFO,
            format=log_format,
            datefmt=date_format,
            handlers=[
                logging.FileHandler(self.log_file, encoding='utf-8'),
                logging.StreamHandler(sys.stdout)
            ]
        )

        self.logger = logging.getLogger('EnhancedOrchestrator')
        
    def _define_initial_steps(self) -> List[DownloadStep]:
        """Define as etapas iniciais do processo"""
        return [
            DownloadStep(
                name="Download Principal",
                script="enhanced_recover_site.py",
                args=[
                    self.url,
                    "--out-dir", str(self.output_dir),
                    "--max-depth", "10",
                    "--timeout", "60",
                    "--workers", "2",
                    "--anti-detection",
                    "--random-delays",
                    "--capture-iframes",
                    "--capture-service-workers"
                ],
                timeout=3600,  # 1 hora
                inactivity_timeout=600  # 10 minutos
            ),
            DownloadStep(
                name="Análise de Dependências",
                script="analyze_dependencies.py",
                args=[self.url, "--out-dir", str(self.output_dir)],
                is_async=True,
                timeout=300,
                inactivity_timeout=60
            ),
            DownloadStep(
                name="Extração de URLs com Falha",
                script="extract_failed_urls.py",
                args=["--log", str(self.log_file), "--output", str(self.output_dir / 'failed_urls.json')],
                timeout=300,
                inactivity_timeout=60
            )
        ]
    
    def _define_final_steps(self) -> List[DownloadStep]:
        """Define as etapas finais do processo"""
        return [
            DownloadStep(
                name="Retry com Múltiplas Estratégias",
                script="retry_failed_downloads.py",
                args=["--out-dir", str(self.output_dir)],
                timeout=1800,  # 30 minutos
                inactivity_timeout=300
            ),
            DownloadStep(
                name="Recuperação Brotli",
                script="recover_failed_with_brotli.py",
                args=["--out-dir", str(self.output_dir)],
                timeout=600,
                inactivity_timeout=120
            ),
            DownloadStep(
                name="Recuperação Selenium",
                script="recover_with_selenium.py",
                args=["--out-dir", str(self.output_dir)],
                timeout=900,
                inactivity_timeout=180
            ),
            DownloadStep(
                name="Quick Fix URLs",
                script="retry_quickfix.py",
                args=["--out-dir", str(self.output_dir)],
                timeout=600,
                inactivity_timeout=120
            ),
            DownloadStep(
                name="Processamento Offline",
                script="enhanced_make_site_offline.py",
                args=[
                    "--root", str(self.output_dir),
                    "--site-base", self.url,
                    "--apply",
                    "--remove-tracking",
                    "--download-fonts",
                    "--download-cdn-libs",
                    "--remove-dead-links",
                    "--verify-patch"
                ],
                timeout=1800,
                inactivity_timeout=300
            ),
            DownloadStep(
                name="Extração de Dados Dinâmicos",
                script="enhanced_build_story_cache.py",
                args=[
                    "--root", str(self.output_dir),
                    "--out", str(self.cache_dir),
                    "--payload-var", "window.__NUXT__",
                    "--story-key", "full_slug",
                    "--fallback-playwright"
                ],
                timeout=1200,
                inactivity_timeout=240
            )
        ]
    
    def run_script(self, step: DownloadStep) -> bool:
        """Executa um script Python com output em tempo real"""
        if step.script == "enhanced_orchestrator.py":
            self.logger.warning("Evitando chamada recursiva")
            return False
            
        cmd = [sys.executable, step.script] + step.args
        self.logger.info(f"[INICIO] Executando: {step.name}")
        self.logger.info(f"[COMANDO] {' '.join(cmd)}")

        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                universal_newlines=True
            )

            last_output = {'time': datetime.now()}
            stopped = {'killed': False}

            def process_output(pipe, is_error=False):
                prefix = "[ERR]" if is_error else "[OUT]"
                while True:
                    line = pipe.readline()
                    if line == '':
                        break
                    if line.strip():
                        try:
                            text = line.strip()
                        except UnicodeDecodeError:
                            try:
                                text = line.decode('utf-8', errors='ignore').strip()
                            except:
                                text = f"[Binary data, {len(line)} bytes]"
                        
                        if is_error and (text.startswith('ERROR') or 'Traceback' in text or 'Exception' in text):
                            self.logger.error(f"{prefix} {text}")
                        else:
                            self.logger.info(f"{prefix} {text}")
                        last_output['time'] = datetime.now()

            # Threads para ler stdout/stderr
            stdout_thread = threading.Thread(target=lambda: process_output(process.stdout, False), daemon=True)
            stderr_thread = threading.Thread(target=lambda: process_output(process.stderr, True), daemon=True)
            stdout_thread.start()
            stderr_thread.start()

            # Thread watcher para timeout/inatividade
            def watcher():
                start = datetime.now()
                while True:
                    if process.poll() is not None:
                        return
                    now = datetime.now()
                    
                    # Timeout total
                    if (now - start).total_seconds() > step.timeout:
                        self.logger.error(f"[ERRO] {step.name} excedeu tempo máximo ({step.timeout}s). Matando processo.")
                        try:
                            process.kill()
                        except Exception:
                            pass
                        stopped['killed'] = True
                        return
                    
                    # Timeout de inatividade
                    if (now - last_output['time']).total_seconds() > step.inactivity_timeout:
                        self.logger.error(f"[ERRO] {step.name} sem output por {(now - last_output['time']).total_seconds():.0f}s -> matando processo")
                        try:
                            process.kill()
                        except Exception:
                            pass
                        stopped['killed'] = True
                        return
                    
                    threading.Event().wait(1)

            watch_thread = threading.Thread(target=watcher, daemon=True)
            watch_thread.start()

            # Aguarda processo terminar
            return_code = process.wait()

            # Garante que threads terminem
            stdout_thread.join(timeout=1)
            stderr_thread.join(timeout=1)
            watch_thread.join(timeout=1)

            if stopped['killed']:
                self.logger.error(f"[ERRO] {step.name} foi terminado pelo watchdog")
                return False

            if return_code == 0:
                self.logger.info(f"[OK] {step.name} completado com sucesso")
                return True
            else:
                self.logger.error(f"[ERRO] {step.name} falhou com código {return_code}")
                return False

        except Exception as e:
            self.logger.error(f"[ERRO] Falha ao executar {step.name}: {e}")
            return False
    
    async def run_async_script(self, step: DownloadStep) -> bool:
        """Executa um script assíncrono"""
        if step.name == "Análise de Dependências":
            return await self.analyze_external_dependencies()
        return False
    
    async def analyze_external_dependencies(self) -> bool:
        """Analisa dependências externas usando Playwright"""
        self.logger.info("Iniciando análise de dependências externas...")
        
        external_deps: Dict[str, Set[str]] = {}
        base_domain = urlparse(self.url).netloc
        
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch()
                page = await browser.new_page()
                
                # Intercepta todas as requisições
                async def handle_request(route):
                    request = route.request
                    url = request.url
                    parsed = urlparse(url)
                    
                    # Se não for do domínio base, registra como dependência externa
                    if parsed.netloc != base_domain:
                        if parsed.netloc not in external_deps:
                            external_deps[parsed.netloc] = set()
                        external_deps[parsed.netloc].add(url)
                        
                        self.logger.debug(f"Dependência externa encontrada: {url}")
                    
                    await route.continue_()
                
                await page.route("**/*", handle_request)
                
                # Navega para a página e espera carregar
                self.logger.info(f"Navegando para {self.url}...")
                await page.goto(self.url, wait_until="networkidle", timeout=30000)
                
                # Rola a página para disparar carregamentos lazy
                self.logger.info("Rolando página para detectar carregamentos lazy...")
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(2000)
                
                # Extrai URLs de elementos HTML e CSS
                self.logger.info("Extraindo URLs de elementos HTML e CSS...")
                urls = await page.evaluate("""() => {
                    const urls = new Set();
                    
                    // Links e elementos com src
                    document.querySelectorAll('[src], [href]').forEach(el => {
                        if (el.src) urls.add(el.src);
                        if (el.href) urls.add(el.href);
                    });
                    
                    // URLs em CSS
                    const sheets = document.styleSheets;
                    for (let sheet of sheets) {
                        try {
                            const rules = sheet.cssRules;
                            for (let rule of rules) {
                                if (rule.cssText) {
                                    const matches = rule.cssText.match(/url\\(['"]?([^'"]*?)['"]?\\)/g);
                                    if (matches) {
                                        matches.forEach(m => {
                                            const url = m.match(/url\\(['"]?([^'"]*?)['"]?\\)/)[1];
                                            urls.add(url);
                                        });
                                    }
                                }
                            }
                        } catch (e) {
                            // Ignora erros de CORS
                        }
                    }
                    
                    return Array.from(urls);
                }""")
                
                # Analisa URLs extraídas
                for url in urls:
                    try:
                        parsed = urlparse(url)
                        if parsed.netloc and parsed.netloc != base_domain:
                            if parsed.netloc not in external_deps:
                                external_deps[parsed.netloc] = set()
                            external_deps[parsed.netloc].add(url)
                    except Exception as e:
                        self.logger.warning(f"Erro ao analisar URL {url}: {e}")
                
                await browser.close()
        
        except Exception as e:
            self.logger.error(f"Erro durante análise de dependências: {e}")
            return False
        
        # Salva relatório
        report_file = self.output_dir / 'external_dependencies.json'
        report = {
            'timestamp': datetime.now().isoformat(),
            'base_url': self.url,
            'dependencies': {
                domain: list(urls) 
                for domain, urls in external_deps.items()
            }
        }
        
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2)
        
        self.logger.info(f"Análise concluída. Encontrados {len(external_deps)} domínios externos.")
        self.logger.info(f"Relatório salvo em: {report_file}")
        
        return True
    
    async def retry_failed_downloads(self) -> Dict[str, List[str]]:
        """Implementa estratégia robusta de retry baseada no arquivo antigo"""
        self.logger.info("Iniciando processo de retry avançado...")
        
        failed_urls_file = self.output_dir / 'failed_urls.json'
        if not failed_urls_file.exists():
            self.logger.warning("Arquivo failed_urls.json não encontrado")
            return {'success': [], 'failed': []}
        
        # Carrega URLs com falha
        try:
            with open(failed_urls_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, dict) and 'failed_urls' in data:
                    failures = [{'url': url} for url in data['failed_urls']]
                else:
                    failures = data if isinstance(data[0], dict) else [{'url': url} for url in data]
        except Exception as e:
            self.logger.error(f"Erro ao ler arquivo de URLs com falha: {e}")
            return {'success': [], 'failed': []}
        
        success_urls = []
        still_failed = []
        
        # Headers personalizados para diferentes cenários
        headers_variations = [
            {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/96.0.4664.45',
                'Accept': '*/*',
                'Accept-Encoding': 'gzip, deflate, br'
            },
            {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Firefox/95.0',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br'
            }
        ]
        
        async def try_download_with_sessions():
            """Tenta download com diferentes sessões/headers"""
            for entry in failures:
                url = entry['url']
                success = False
                
                # Limpa a URL se necessário (baseado no retry_quickfix.py)
                cleaned_url = self._clean_url(url)
                
                for headers in headers_variations:
                    try:
                        timeout = aiohttp.ClientTimeout(total=30)
                        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
                            async with session.get(cleaned_url) as resp:
                                if resp.status == 200:
                                    # Determina caminho de salvamento
                                    parsed = urlparse(cleaned_url)
                                    rel_path = parsed.path.lstrip('/')
                                    save_path = self.output_dir / rel_path
                                    
                                    # Garante que o diretório existe
                                    save_path.parent.mkdir(parents=True, exist_ok=True)
                                    
                                    # Salva o arquivo
                                    data = await resp.read()
                                    
                                    # Verifica se precisa descomprimir Brotli
                                    content_encoding = resp.headers.get('Content-Encoding', '').lower()
                                    if 'br' in content_encoding:
                                        try:
                                            data = brotli.decompress(data)
                                        except Exception as e:
                                            self.logger.warning(f"Falha na descompressão Brotli: {e}")
                                    
                                    with open(save_path, 'wb') as f:
                                        f.write(data)
                                        
                                    success = True
                                    success_urls.append(cleaned_url)
                                    self.logger.info(f"Download com sucesso: {cleaned_url}")
                                    break
                                    
                    except Exception as e:
                        self.logger.debug(f"Falha no download de {cleaned_url}: {e}")
                        continue
                        
                if not success:
                    still_failed.append(cleaned_url)
        
        # Executa downloads em paralelo
        await try_download_with_sessions()
        
        # Para URLs que ainda falharam, tenta com Playwright
        if still_failed:
            self.logger.info(f"Tentando {len(still_failed)} URLs com Playwright...")
            playwright_success = []
            
            async with async_playwright() as p:
                browser = await p.chromium.launch()
                context = await browser.new_context()
                page = await context.new_page()
                
                for url in still_failed:
                    try:
                        response = await page.goto(url, timeout=30000)
                        if response and response.ok:
                            content = await response.body()
                            
                            # Salva o arquivo
                            parsed = urlparse(url)
                            rel_path = parsed.path.lstrip('/')
                            save_path = self.output_dir / rel_path
                            
                            save_path.parent.mkdir(parents=True, exist_ok=True)
                            with open(save_path, 'wb') as f:
                                f.write(content)
                                
                            playwright_success.append(url)
                            still_failed.remove(url)
                            self.logger.info(f"Download via Playwright: {url}")
                            
                    except Exception as e:
                        self.logger.debug(f"Falha Playwright para {url}: {e}")
                        
                await browser.close()
            
            success_urls.extend(playwright_success)
        
        # Atualiza relatório
        report = {
            'timestamp': datetime.now().isoformat(),
            'total_retry': len(failures),
            'success': success_urls,
            'failed': still_failed
        }
        
        report_file = self.output_dir / 'retry_report.json'
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2)
        
        self.logger.info(f"Retry concluído: {len(success_urls)} sucesso, {len(still_failed)} falhas")
        return {'success': success_urls, 'failed': still_failed}
    
    def _clean_url(self, url: str) -> str:
        """Limpa URL baseado no retry_quickfix.py"""
        # Normaliza escape sequences
        s = url.replace('\\u002F', '/')
        s = s.replace('\\/', '/')
        s = s.replace('\\\\', '/')
        s = s.replace('\\', '/')
        s = s.replace('http:/', 'http://').replace('https:/', 'https://')
        
        # Procura por hosts conhecidos
        known_hosts = ['a.storyblok.com', 'cdn.jsdelivr.net', 'cdn.storyblok.com', 'storyblok.com']
        for host in known_hosts:
            idx = s.find(host)
            if idx != -1:
                rest = s[idx + len(host):]
                if not rest.startswith('/'):
                    rest = '/' + rest.lstrip('/\\')
                return 'https://' + host + rest
        
        # Fallback para padrão /journal/host/
        m = re.search(r'/journal/([a-z0-9.-]+)(/.*)', s)
        if m:
            host = m.group(1)
            rest = m.group(2)
            return 'https://' + host + rest
        
        return url
    
    def save_checkpoint(self):
        """Salva o estado atual do download"""
        checkpoint = {
            'timestamp': datetime.now().isoformat(),
            'url': self.url,
            'output_dir': str(self.output_dir),
            'failed_downloads': self.failed_downloads,
            'status': self.status
        }
        
        try:
            with open(self.checkpoint_file, 'w', encoding='utf-8') as f:
                json.dump(checkpoint, f, indent=2)
            self.logger.info("[OK] Checkpoint salvo")
        except Exception as e:
            self.logger.error(f"[ERRO] Falha ao salvar checkpoint: {e}")
            
    def load_checkpoint(self):
        """Carrega estado anterior do download"""
        if not self.checkpoint_file.exists():
            return {}
        try:
            with open(self.checkpoint_file, 'r', encoding='utf-8') as f:
                checkpoint = json.load(f)
                self.status = checkpoint.get('status', {})
                return checkpoint
        except Exception as e:
            self.logger.error(f"[ERRO] Falha ao carregar checkpoint: {e}")
            return {}
    
    async def run_single_step(self, step_name: str) -> bool:
        """Executa uma única etapa nomeada"""
        # Procura nas etapas iniciais
        for step in self.initial_steps:
            if step.name.lower() == step_name.lower():
                self.logger.info(f"=== Executando etapa única: {step.name} ===")
                if step.is_async:
                    success = await self.run_async_script(step)
                else:
                    success = self.run_script(step)
                if success:
                    self.status[step.name] = True
                    self.save_checkpoint()
                return success
        
        # Procura nas etapas finais
        for step in self.final_steps:
            if step.name.lower() == step_name.lower():
                self.logger.info(f"=== Executando etapa única: {step.name} ===")
                if step.is_async:
                    success = await self.run_async_script(step)
                else:
                    success = self.run_script(step)
                if success:
                    self.status[step.name] = True
                    self.save_checkpoint()
                return success
        
        self.logger.error(f"Etapa não encontrada: {step_name}")
        return False
    
    async def run(self) -> bool:
        """Executa o processo completo de download"""
        self.logger.info("=== Iniciando processo de download ===")
        start_time = datetime.now()
        
        # Executa etapas iniciais
        for step in self.initial_steps:
            if self.resume and self.status.get(step.name, False):
                self.logger.info(f"[SKIP] {step.name} já completado")
                continue
            
            self.logger.info(f"\n=== Executando: {step.name} ===")
            if step.is_async:
                success = await self.run_async_script(step)
            else:
                success = self.run_script(step)
            
            if not success:
                self.logger.error(f"[ERRO] Processo interrompido em: {step.name}")
                return False
            
            self.status[step.name] = True
            self.save_checkpoint()
        
        # Executa retry avançado
        self.logger.info("\n=== Executando Retry Avançado ===")
        retry_result = await self.retry_failed_downloads()
        self.status["Retry Avançado"] = True
        self.save_checkpoint()
        
        # Executa etapas finais
        for step in self.final_steps:
            if self.resume and self.status.get(step.name, False):
                self.logger.info(f"[SKIP] {step.name} já completado")
                continue
            
            self.logger.info(f"\n=== Executando: {step.name} ===")
            if step.is_async:
                success = await self.run_async_script(step)
            else:
                success = self.run_script(step)
            
            if not success:
                self.logger.error(f"[ERRO] Processo interrompido em: {step.name}")
                return False
            
            self.status[step.name] = True
            self.save_checkpoint()
        
        duration = datetime.now() - start_time
        self.logger.info(f"=== Processo finalizado em {duration} ===")
        return True

async def main():
    import argparse
    parser = argparse.ArgumentParser(description="Orquestrador melhorado para download de sites")
    parser.add_argument("--url", default="https://kprverse.com", help="URL do site para download")
    parser.add_argument("--out-dir", default="downloaded_site", help="Diretório de saída")
    parser.add_argument("--resume", action="store_true", help="Retoma download anterior")
    parser.add_argument("--list-steps", action="store_true", help="Lista as etapas disponíveis")
    parser.add_argument("--step", help="Executa apenas a etapa nomeada")
    args = parser.parse_args()
    
    orchestrator = EnhancedOrchestrator(args.url, args.out_dir, args.resume)
    
    if args.list_steps:
        print("Etapas disponíveis:")
        for step in orchestrator.initial_steps:
            print(f"  {step.name}")
        for step in orchestrator.final_steps:
            print(f"  {step.name}")
        return
    
    if args.step:
        ok = await orchestrator.run_single_step(args.step)
        if not ok:
            sys.exit(2)
        return
    
    ok = await orchestrator.run()
    if not ok:
        sys.exit(2)

if __name__ == "__main__":
    asyncio.run(main())

