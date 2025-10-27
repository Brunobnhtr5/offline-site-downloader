#!/usr/bin/env python3
"""
auto_download.py - Script automático para download completo de sites

Este script executa todo o processo de download de forma automática:
1. Download do site com enhanced_recover_site.py
2. Processamento offline com enhanced_make_site_offline.py  
3. Extração de dados com enhanced_build_story_cache.py
4. Inicialização do servidor local

Com feedback visual completo e tratamento de erros robusto.

Usage:
    python auto_download.py [--url URL] [--out-dir DIR] [--clean-first]
"""

import os
import sys
import asyncio
import logging
import argparse
import subprocess
import time
from pathlib import Path
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('auto_download.log', encoding='utf-8')
    ]
)

class AutoDownloader:
    """Downloader automático com feedback visual completo"""
    
    def __init__(self, url: str, out_dir: Path, clean_first: bool = False):
        self.url = url
        self.out_dir = Path(out_dir)
        self.clean_first = clean_first
        self.logger = logging.getLogger(__name__)
        self.script_dir = Path(__file__).parent
        self.start_time = datetime.now()
        
        # Diretórios do processo
        self.downloaded_dir = self.out_dir / 'downloaded'
        self.processed_dir = self.out_dir / 'processed'
        self.cache_dir = self.out_dir / 'api_cache'
        self.reports_dir = self.out_dir / 'reports'
        
    async def run(self) -> bool:
        """Executa o processo completo de download"""
        try:
            self._print_header()
            
            # Etapa 1: Verificações prévias
            if not await self._step_1_pre_checks():
                return False
            
            # Etapa 2: Limpeza (se solicitada)
            if self.clean_first:
                if not await self._step_2_cleanup():
                    return False
            
            # Etapa 3: Download principal
            if not await self._step_3_download():
                return False
            
            # Etapa 4: Processamento offline
            if not await self._step_4_offline_processing():
                return False
            
            # Etapa 5: Retry de falhas
            if not await self._step_5_retry_failed():
                return False
            
            # Etapa 6: Extração de dados
            if not await self._step_6_data_extraction():
                return False
            
            # Etapa 7: Verificação final
            if not await self._step_7_verification():
                return False
            
            # Etapa 8: Inicializar servidor
            await self._step_8_start_server()
            
            self._print_success()
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Erro durante processo: {e}")
            self._print_error()
            return False
    
    def _print_header(self):
        """Imprime cabeçalho do processo"""
        print("\n" + "="*80)
        print("🚀 DOWNLOAD AUTOMÁTICO DE SITE")
        print("="*80)
        print(f"🌐 URL: {self.url}")
        print(f"📁 Diretório: {self.out_dir}")
        print(f"🕐 Início: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print("="*80)
    
    def _print_step(self, step_num: int, title: str, description: str = ""):
        """Imprime cabeçalho de uma etapa"""
        print(f"\n📋 ETAPA {step_num}: {title}")
        if description:
            print(f"   {description}")
        print("-" * 60)
    
    def _print_success(self):
        """Imprime mensagem de sucesso"""
        duration = datetime.now() - self.start_time
        print("\n" + "="*80)
        print("✅ PROCESSO CONCLUÍDO COM SUCESSO!")
        print("="*80)
        print(f"🕐 Duração total: {duration}")
        print(f"📁 Arquivos salvos em: {self.out_dir}")
        print(f"🌐 Site disponível em: http://localhost:8000")
        print("="*80)
    
    def _print_error(self):
        """Imprime mensagem de erro"""
        print("\n" + "="*80)
        print("❌ PROCESSO FALHOU!")
        print("="*80)
        print("Verifique os logs para detalhes do erro.")
        print("="*80)
    
    async def _step_1_pre_checks(self) -> bool:
        """Etapa 1: Verificações prévias"""
        self._print_step(1, "VERIFICAÇÕES PRÉVIAS", "Verificando dependências e permissões")
        
        # Verificar scripts necessários
        required_scripts = [
            'enhanced_recover_site.py',
            'enhanced_make_site_offline.py',
            'enhanced_build_story_cache.py',
            'local_server_offline.py'
        ]
        
        missing_scripts = []
        for script in required_scripts:
            script_path = self.script_dir / script
            if script_path.exists():
                self.logger.info(f"✅ {script} encontrado")
            else:
                self.logger.error(f"❌ {script} não encontrado")
                missing_scripts.append(script)
        
        if missing_scripts:
            self.logger.error(f"Scripts ausentes: {missing_scripts}")
            return False
        
        # Verificar permissões
        try:
            self.out_dir.mkdir(parents=True, exist_ok=True)
            test_file = self.out_dir / 'test_permission.tmp'
            test_file.write_text('test')
            test_file.unlink()
            self.logger.info("✅ Permissões de escrita OK")
        except Exception as e:
            self.logger.error(f"❌ Erro de permissão: {e}")
            return False
        
        self.logger.info("✅ Verificações prévias concluídas")
        return True
    
    async def _step_2_cleanup(self) -> bool:
        """Etapa 2: Limpeza do diretório"""
        self._print_step(2, "LIMPEZA", "Limpando diretório de saída")
        
        try:
            clean_script = self.script_dir / 'clean_download_directory.py'
            if clean_script.exists():
                cmd = [sys.executable, str(clean_script), '--dir', str(self.out_dir), '--force']
                result = subprocess.run(cmd, capture_output=True, text=True)
                
                if result.returncode == 0:
                    self.logger.info("✅ Limpeza concluída")
                    return True
                else:
                    self.logger.warning(f"⚠️ Limpeza falhou: {result.stderr}")
                    return True  # Continuar mesmo se limpeza falhar
            else:
                self.logger.warning("⚠️ Script de limpeza não encontrado, pulando...")
                return True
        except Exception as e:
            self.logger.error(f"❌ Erro durante limpeza: {e}")
            return True  # Continuar mesmo se limpeza falhar
    
    async def _step_3_download(self) -> bool:
        """Etapa 3: Download do site com múltiplas estratégias"""
        self._print_step(3, "DOWNLOAD DO SITE", "Baixando site com estratégias robustas")
        
        # Primeira tentativa: enhanced_recover_site.py
        if not await self._try_enhanced_recover():
            self.logger.warning("⚠️ Enhanced recover falhou, tentando estratégias alternativas...")
            
            # Segunda tentativa: recover_site.py (script antigo que funcionava)
            if not await self._try_legacy_recover():
                self.logger.warning("⚠️ Legacy recover falhou, tentando orquestrador...")
                
                # Terceira tentativa: enhanced_orchestrator.py
                if not await self._try_orchestrator():
                    self.logger.error("❌ Todas as estratégias de download falharam")
                    return False
        
        return True
    
    async def _try_enhanced_recover(self) -> bool:
        """Tenta download com enhanced_recover_site.py"""
        try:
            download_script = self.script_dir / 'enhanced_recover_site.py'
            cmd = [
                sys.executable, str(download_script),
                self.url,
                '--out-dir', str(self.downloaded_dir),
                '--max-depth', '10',
                '--timeout', '60',
                '--workers', '2',
                '--anti-detection',
                '--random-delays',
                '--capture-iframes',
                '--capture-service-workers'
            ]
            
            self.logger.info(f"🚀 Tentativa 1: Enhanced Recover")
            return await self._run_command(cmd)
                
        except Exception as e:
            self.logger.error(f"❌ Erro no enhanced recover: {e}")
            return False
    
    async def _try_legacy_recover(self) -> bool:
        """Tenta download com recover_site.py (script antigo)"""
        try:
            download_script = self.script_dir / 'recover_site.py'
            if not download_script.exists():
                self.logger.warning("⚠️ recover_site.py não encontrado")
                return False
            
            cmd = [
                sys.executable, str(download_script),
                self.url,
                '--out-dir', str(self.downloaded_dir),
                '--max-depth', '10',
                '--timeout', '60',
                '--workers', '2',
                '--compress'
            ]
            
            self.logger.info(f"🚀 Tentativa 2: Legacy Recover")
            return await self._run_command(cmd)
                
        except Exception as e:
            self.logger.error(f"❌ Erro no legacy recover: {e}")
            return False
    
    async def _try_orchestrator(self) -> bool:
        """Tenta download com enhanced_orchestrator.py"""
        try:
            orchestrator_script = self.script_dir / 'enhanced_orchestrator.py'
            if not orchestrator_script.exists():
                self.logger.warning("⚠️ enhanced_orchestrator.py não encontrado")
                return False
            
            cmd = [
                sys.executable, str(orchestrator_script),
                '--url', self.url,
                '--out-dir', str(self.downloaded_dir)
            ]
            
            self.logger.info(f"🚀 Tentativa 3: Enhanced Orchestrator")
            return await self._run_command(cmd)
                
        except Exception as e:
            self.logger.error(f"❌ Erro no orchestrator: {e}")
            return False
    
    async def _run_command(self, cmd: List[str]) -> bool:
        """Executa comando com output em tempo real"""
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT
            )
            
            # Ler output em tempo real
            while True:
                line = await process.stdout.readline()
                if not line:
                    break
                print(line.decode().strip())
            
            await process.wait()
            
            if process.returncode == 0:
                self.logger.info("✅ Comando executado com sucesso!")
                return True
            else:
                self.logger.error(f"❌ Comando falhou (código {process.returncode})")
                return False
                
        except Exception as e:
            self.logger.error(f"❌ Erro executando comando: {e}")
            return False
    
    async def _step_4_offline_processing(self) -> bool:
        """Etapa 4: Processamento offline"""
        self._print_step(4, "PROCESSAMENTO OFFLINE", "Processando site para uso offline")
        
        try:
            offline_script = self.script_dir / 'enhanced_make_site_offline.py'
            cmd = [
                sys.executable, str(offline_script),
                '--root', str(self.downloaded_dir),
                '--site-base', self.url,
                '--apply',
                '--remove-tracking',
                '--download-fonts',
                '--download-cdn-libs',
                '--remove-dead-links',
                '--verify-patch',
                '--report', str(self.reports_dir / 'offline_report.json')
            ]
            
            # Criar diretório de relatórios
            self.reports_dir.mkdir(parents=True, exist_ok=True)
            
            self.logger.info(f"🔧 Executando: {' '.join(cmd)}")
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT
            )
            
            # Ler output em tempo real
            while True:
                line = await process.stdout.readline()
                if not line:
                    break
                print(line.decode().strip())
            
            await process.wait()
            
            if process.returncode == 0:
                self.logger.info("✅ Processamento offline concluído!")
                return True
            else:
                self.logger.error(f"❌ Processamento offline falhou (código {process.returncode})")
                return False
                
        except Exception as e:
            self.logger.error(f"❌ Erro durante processamento offline: {e}")
            return False
    
    async def _step_5_retry_failed(self) -> bool:
        """Etapa 5: Retry de URLs que falharam"""
        self._print_step(5, "RETRY DE FALHAS", "Tentando recuperar URLs que falharam")
        
        # Verifica se há arquivo de URLs com falha
        failed_urls_file = self.downloaded_dir / 'failed_urls.json'
        if not failed_urls_file.exists():
            self.logger.info("ℹ️ Nenhum arquivo de URLs com falha encontrado")
            return True
        
        try:
            # Primeira tentativa: enhanced_retry_system.py
            retry_script = self.script_dir / 'enhanced_retry_system.py'
            if retry_script.exists():
                cmd = [
                    sys.executable, str(retry_script),
                    '--input', str(failed_urls_file),
                    '--out-dir', str(self.downloaded_dir),
                    '--max-concurrent', '3'
                ]
                
                self.logger.info(f"🔄 Tentativa 1: Enhanced Retry System")
                if await self._run_command(cmd):
                    self.logger.info("✅ Enhanced retry concluído!")
                    return True
            
            # Segunda tentativa: retry_failed_downloads.py (script antigo)
            legacy_retry_script = self.script_dir / 'retry_failed_downloads.py'
            if legacy_retry_script.exists():
                cmd = [
                    sys.executable, str(legacy_retry_script),
                    '--out-dir', str(self.downloaded_dir)
                ]
                
                self.logger.info(f"🔄 Tentativa 2: Legacy Retry System")
                if await self._run_command(cmd):
                    self.logger.info("✅ Legacy retry concluído!")
                    return True
            
            # Terceira tentativa: retry_quickfix.py (script antigo)
            quickfix_script = self.script_dir / 'retry_quickfix.py'
            if quickfix_script.exists():
                cmd = [
                    sys.executable, str(quickfix_script),
                    '--out-dir', str(self.downloaded_dir)
                ]
                
                self.logger.info(f"🔄 Tentativa 3: Quick Fix System")
                if await self._run_command(cmd):
                    self.logger.info("✅ Quick fix concluído!")
                    return True
            
            self.logger.warning("⚠️ Todos os sistemas de retry falharam, continuando...")
            return True  # Continuar mesmo se retry falhar
                
        except Exception as e:
            self.logger.warning(f"⚠️ Erro durante retry: {e}, continuando...")
            return True  # Continuar mesmo se retry falhar
    
    async def _step_6_data_extraction(self) -> bool:
        """Etapa 6: Extração de dados"""
        self._print_step(6, "EXTRAÇÃO DE DADOS", "Extraindo dados dinâmicos do site")
        
        try:
            cache_script = self.script_dir / 'enhanced_build_story_cache.py'
            if not cache_script.exists():
                self.logger.warning("⚠️ Script de extração não encontrado, pulando...")
                return True
            
            cmd = [
                sys.executable, str(cache_script),
                '--root', str(self.downloaded_dir),
                '--out', str(self.cache_dir),
                '--payload-var', 'window.__NUXT__',
                '--story-key', 'full_slug',
                '--fallback-playwright',
                '--report', str(self.reports_dir / 'extraction_report.json')
            ]
            
            self.logger.info(f"📊 Executando: {' '.join(cmd)}")
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT
            )
            
            # Ler output em tempo real
            while True:
                line = await process.stdout.readline()
                if not line:
                    break
                print(line.decode().strip())
            
            await process.wait()
            
            if process.returncode == 0:
                self.logger.info("✅ Extração de dados concluída!")
                return True
            else:
                self.logger.warning(f"⚠️ Extração de dados falhou (código {process.returncode}), continuando...")
                return True  # Continuar mesmo se extração falhar
                
        except Exception as e:
            self.logger.warning(f"⚠️ Erro durante extração de dados: {e}, continuando...")
            return True  # Continuar mesmo se extração falhar
    
    async def _step_7_verification(self) -> bool:
        """Etapa 7: Verificação final"""
        self._print_step(7, "VERIFICAÇÃO FINAL", "Verificando resultados do download")
        
        if not self.downloaded_dir.exists():
            self.logger.error("❌ Diretório de download não existe!")
            return False
        
        # Verificar se há arquivos
        files = list(self.downloaded_dir.rglob('*'))
        if not files:
            self.logger.error("❌ Nenhum arquivo foi baixado!")
            return False
        
        # Verificar se há index.html
        index_file = self.downloaded_dir / 'index.html'
        if not index_file.exists():
            self.logger.warning("⚠️ index.html não encontrado na raiz")
        
        self.logger.info(f"✅ Verificação concluída! {len(files)} arquivos encontrados.")
        
        # Mostrar alguns arquivos baixados
        html_files = [f for f in files if f.suffix.lower() == '.html']
        if html_files:
            self.logger.info("📄 Arquivos HTML encontrados:")
            for html_file in html_files[:5]:  # Mostrar apenas os primeiros 5
                rel_path = html_file.relative_to(self.downloaded_dir)
                self.logger.info(f"  - {rel_path}")
            if len(html_files) > 5:
                self.logger.info(f"  ... e mais {len(html_files) - 5} arquivos HTML")
        
        return True
    
    async def _step_8_start_server(self):
        """Etapa 8: Inicializar servidor"""
        self._print_step(8, "INICIALIZAÇÃO DO SERVIDOR", "Iniciando servidor local")
        
        try:
            server_script = self.script_dir / 'local_server_offline.py'
            if not server_script.exists():
                self.logger.warning("⚠️ Script do servidor não encontrado, pulando...")
                return
            
            cmd = [
                sys.executable, str(server_script),
                '--root', str(self.downloaded_dir),
                '--port', '8000',
                '--host', '0.0.0.0',
                '--cache-dir', str(self.cache_dir),
                '--log-requests'
            ]
            
            self.logger.info(f"🌐 Iniciando servidor: {' '.join(cmd)}")
            self.logger.info("🌐 Servidor será iniciado em segundo plano...")
            self.logger.info("🌐 Acesse: http://localhost:8000")
            
            # Iniciar servidor em segundo plano
            subprocess.Popen(cmd)
            
            self.logger.info("✅ Servidor iniciado com sucesso!")
            
        except Exception as e:
            self.logger.error(f"❌ Erro ao iniciar servidor: {e}")

async def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('--url', default='https://kprverse.com/',
                       help='URL para baixar (default: https://kprverse.com/)')
    parser.add_argument('--out-dir', type=Path, default='downloaded_site',
                       help='Diretório de saída (default: downloaded_site)')
    parser.add_argument('--clean-first', action='store_true',
                       help='Limpar diretório antes de iniciar')
    
    args = parser.parse_args()
    
    # Criar downloader e executar
    downloader = AutoDownloader(args.url, args.out_dir, args.clean_first)
    success = await downloader.run()
    
    if not success:
        sys.exit(1)

if __name__ == '__main__':
    asyncio.run(main())
