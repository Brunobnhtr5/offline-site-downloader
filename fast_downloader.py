#!/usr/bin/env python3
"""
fast_downloader.py - Sistema de download rápido usando apenas códigos novos

Este script usa APENAS os códigos novos (enhanced) que são mais rápidos e eficientes,
sem fallbacks para códigos antigos que causam lentidão.

Usage:
    python fast_downloader.py --url https://kprverse.com/ --out-dir downloaded_site
"""

import asyncio
import json
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set
import argparse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('fast_downloader.log', encoding='utf-8')
    ]
)

class FastDownloader:
    """Sistema de download rápido usando apenas códigos novos"""
    
    def __init__(self, url: str, out_dir: str, resume: bool = False, clean_first: bool = False):
        self.url = url
        self.out_dir = Path(out_dir)
        self.resume = resume
        self.clean_first = clean_first
        self.script_dir = Path(__file__).parent
        self.start_time = datetime.now()
        
        # Diretórios
        self.downloaded_dir = self.out_dir / 'downloaded'
        self.processed_dir = self.out_dir / 'processed'
        self.cache_dir = self.out_dir / 'api_cache'
        self.reports_dir = self.out_dir / 'reports'
        
        # Status e checkpointing
        self.checkpoint_file = self.out_dir / 'fast_downloader_checkpoint.json'
        self.status = {}
        self.failed_urls = []
        
        # Configuração de logging
        self.logger = logging.getLogger('FastDownloader')
        
        # Carrega checkpoint se existir
        if resume:
            self.load_checkpoint()
    
    def load_checkpoint(self):
        """Carrega checkpoint anterior"""
        if not self.checkpoint_file.exists():
            return
        
        try:
            with open(self.checkpoint_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.status = data.get('status', {})
                self.failed_urls = data.get('failed_urls', [])
                self.logger.info(f"Checkpoint carregado: {len(self.status)} etapas completadas")
        except Exception as e:
            self.logger.error(f"Erro ao carregar checkpoint: {e}")
    
    def save_checkpoint(self):
        """Salva checkpoint atual"""
        try:
            checkpoint = {
                'timestamp': datetime.now().isoformat(),
                'url': self.url,
                'out_dir': str(self.out_dir),
                'status': self.status,
                'failed_urls': self.failed_urls
            }
            
            with open(self.checkpoint_file, 'w', encoding='utf-8') as f:
                json.dump(checkpoint, f, indent=2, ensure_ascii=False)
            
            self.logger.info("Checkpoint salvo")
        except Exception as e:
            self.logger.error(f"Erro ao salvar checkpoint: {e}")
    
    def _print_header(self):
        """Imprime cabeçalho do processo"""
        print("\n" + "="*80)
        print("🚀 FAST DOWNLOADER - APENAS CÓDIGOS NOVOS")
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
    
    async def _run_script(self, script_name: str, args: List[str], timeout: int = 600) -> bool:
        """Executa um script com timeout e monitoramento"""
        script_path = self.script_dir / script_name
        if not script_path.exists():
            self.logger.error(f"Script não encontrado: {script_name}")
            return False
        
        cmd = [sys.executable, str(script_path)] + args
        self.logger.info(f"Executando: {' '.join(cmd)}")
        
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
                try:
                    print(line.decode('utf-8', errors='ignore').strip())
                except Exception as e:
                    self.logger.debug(f"Error decoding output: {e}")
            
            await asyncio.wait_for(process.wait(), timeout=timeout)
            
            if process.returncode == 0:
                self.logger.info(f"✅ {script_name} executado com sucesso!")
                return True
            else:
                self.logger.error(f"❌ {script_name} falhou (código {process.returncode})")
                return False
                
        except asyncio.TimeoutError:
            self.logger.error(f"❌ {script_name} excedeu timeout de {timeout}s")
            process.kill()
            return False
        except Exception as e:
            self.logger.error(f"❌ Erro executando {script_name}: {e}")
            return False
    
    async def _step_1_pre_checks(self) -> bool:
        """Etapa 1: Verificações prévias"""
        self._print_step(1, "VERIFICAÇÕES PRÉVIAS", "Verificando dependências e permissões")
        
        # Verificar scripts necessários (APENAS OS NOVOS CORRIGIDOS)
        required_scripts = [
            'enhanced_recover_site_parallel.py',  # NOVO: Versão com download paralelo
            'enhanced_retry_system_improved.py',  # NOVO: Sistema de retry melhorado
            'enhanced_url_normalizer.py',
            'enhanced_make_site_offline_fixed.py',  # NOVO: Versão corrigida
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
            self.logger.error("❌ NÃO CONTINUANDO - Scripts novos são obrigatórios!")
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
        if not self.clean_first:
            self.logger.info("⏭️ Limpeza pulada (--clean-first não especificado)")
            return True
            
        self._print_step(2, "LIMPEZA", "Limpando diretório de saída")
        
        try:
            # Remove arquivos de checkpoint antigos
            for checkpoint_file in self.out_dir.glob('*checkpoint*.json'):
                checkpoint_file.unlink()
                self.logger.info(f"Removido checkpoint antigo: {checkpoint_file}")
            
            # Limpa diretórios de saída
            for dir_path in [self.downloaded_dir, self.processed_dir, self.cache_dir, self.reports_dir]:
                if dir_path.exists():
                    import shutil
                    shutil.rmtree(dir_path)
                    self.logger.info(f"Removido diretório: {dir_path}")
            
            self.logger.info("✅ Limpeza concluída")
            return True
        except Exception as e:
            self.logger.error(f"❌ Erro durante limpeza: {e}")
            return True  # Continuar mesmo se limpeza falhar
    
    async def _step_3_download_primary(self) -> bool:
        """Etapa 3: Download principal APENAS com enhanced_recover_site.py"""
        self._print_step(3, "DOWNLOAD PRINCIPAL", "Baixando site com enhanced_recover_site.py")
        
        # APENAS enhanced_recover_site_parallel.py - COM DOWNLOAD PARALELO
        if await self._run_script('enhanced_recover_site_parallel.py', [
            self.url,
            '--out-dir', str(self.downloaded_dir),
            '--max-depth', '10',
            '--timeout', '30',  # Timeout base reduzido (será dinâmico)
            '--workers', '4',  # Mais workers para velocidade
            '--anti-detection',
            '--random-delays',
            '--capture-iframes',
            '--capture-service-workers',
            '--skip-existing',  # NOVO: Pular arquivos existentes
            '--verify-file-size',  # NOVO: Verificar tamanho dos arquivos
            '--max-file-size', '209715200',  # 200MB máximo
            '--max-video-size', '524288000',  # 500MB máximo para vídeos
            '--max-image-size', '52428800',  # 50MB máximo para imagens
            '--dynamic-timeout',  # NOVO: Timeout baseado no tamanho
            '--parallel-large-files',  # NOVO: Download paralelo de arquivos grandes
            '--large-file-threshold', '10485760',  # 10MB threshold para paralelo
            '--max-parallel-downloads', '3',  # Máximo 3 downloads paralelos
            '--log', str(self.out_dir / 'download.log')  # NOVO: Salvar logs em arquivo
        ], timeout=3600):
            self.logger.info("✅ Download principal concluído com enhanced_recover_site_parallel.py")
            return True
        
        self.logger.error("❌ enhanced_recover_site_parallel.py falhou - NÃO USANDO FALLBACKS ANTIGOS")
        return False
    
    async def _step_4_normalize_urls(self) -> bool:
        """Etapa 4: Normalização de URLs"""
        self._print_step(4, "NORMALIZAÇÃO DE URLs", "Normalizando URLs com escape sequences")
        
        failed_urls_file = self.downloaded_dir / 'failed_urls.json'
        if not failed_urls_file.exists():
            self.logger.info("ℹ️ Nenhum arquivo de URLs com falha encontrado")
            return True
        
        normalized_file = self.downloaded_dir / 'normalized_urls.json'
        
        if await self._run_script('enhanced_url_normalizer.py', [
            '--input', str(failed_urls_file),
            '--output', str(normalized_file)
        ], timeout=300):
            self.logger.info("✅ Normalização de URLs concluída")
            return True
        else:
            self.logger.warning("⚠️ Normalização de URLs falhou, continuando...")
            return True
    
    async def _step_5_retry_failed(self) -> bool:
        """Etapa 5: Retry robusto APENAS com enhanced_retry_system.py"""
        self._print_step(5, "RETRY ROBUSTO", "Tentando recuperar URLs que falharam")
        
        failed_urls_file = self.downloaded_dir / 'failed_urls.json'
        if not failed_urls_file.exists():
            self.logger.info("ℹ️ Nenhum arquivo de URLs com falha encontrado")
            return True
        
        # APENAS enhanced_retry_system.py - SEM FALLBACKS ANTIGOS
        if await self._run_script('enhanced_retry_system.py', [
            '--input', str(failed_urls_file),
            '--out-dir', str(self.downloaded_dir),
            '--max-concurrent', '5'  # Mais concorrência para velocidade
        ], timeout=1800):
            self.logger.info("✅ Retry robusto concluído com enhanced_retry_system.py")
            return True
        
        self.logger.warning("⚠️ enhanced_retry_system.py falhou, continuando...")
        return True
    
    async def _step_6_offline_processing(self) -> bool:
        """Etapa 6: Processamento offline"""
        self._print_step(6, "PROCESSAMENTO OFFLINE", "Processando site para uso offline")
        
        if await self._run_script('enhanced_make_site_offline_fixed.py', [
            '--root', str(self.downloaded_dir),
            '--site-base', self.url,
            '--apply',
            '--remove-tracking',
            '--download-fonts',
            '--download-cdn-libs',
            '--remove-dead-links',
            '--verify-patch'
        ], timeout=1800):
            self.logger.info("✅ Processamento offline concluído")
            return True
        else:
            self.logger.warning("⚠️ Processamento offline falhou, continuando...")
            return True
    
    async def _step_7_data_extraction(self) -> bool:
        """Etapa 7: Extração de dados dinâmicos"""
        self._print_step(7, "EXTRAÇÃO DE DADOS", "Extraindo dados dinâmicos do site")
        
        if await self._run_script('enhanced_build_story_cache.py', [
            '--root', str(self.downloaded_dir),
            '--out', str(self.cache_dir),
            '--payload-var', 'window.__NUXT__',
            '--story-key', 'full_slug',
            '--fallback-playwright'
        ], timeout=1200):
            self.logger.info("✅ Extração de dados concluída")
            return True
        else:
            self.logger.warning("⚠️ Extração de dados falhou, continuando...")
            return True
    
    async def _step_8_verification(self) -> bool:
        """Etapa 8: Verificação final"""
        self._print_step(8, "VERIFICAÇÃO FINAL", "Verificando resultados do download")
        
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
    
    async def _step_9_start_server(self):
        """Etapa 9: Inicializar servidor"""
        self._print_step(9, "INICIALIZAÇÃO DO SERVIDOR", "Iniciando servidor local")
        
        try:
            if await self._run_script('local_server_offline.py', [
                '--root', str(self.downloaded_dir),
                '--port', '8000',
                '--host', '0.0.0.0',
                '--cache-dir', str(self.cache_dir),
                '--log-requests'
            ], timeout=60):
                self.logger.info("✅ Servidor iniciado com sucesso!")
                self.logger.info("🌐 Acesse: http://localhost:8000")
            else:
                self.logger.warning("⚠️ Falha ao iniciar servidor, mas download foi concluído")
        except Exception as e:
            self.logger.error(f"❌ Erro ao iniciar servidor: {e}")
    
    async def run(self) -> bool:
        """Executa o processo completo de download"""
        try:
            self._print_header()
            
            # Etapa 1: Verificações prévias
            if not await self._step_1_pre_checks():
                return False
            
            # Etapa 2: Limpeza
            if not await self._step_2_cleanup():
                return False
            
            # Etapa 3: Download principal
            if not await self._step_3_download_primary():
                return False
            
            # Etapa 4: Normalização de URLs
            if not await self._step_4_normalize_urls():
                return False
            
            # Etapa 5: Retry robusto
            if not await self._step_5_retry_failed():
                return False
            
            # Etapa 6: Processamento offline
            if not await self._step_6_offline_processing():
                return False
            
            # Etapa 7: Extração de dados
            if not await self._step_7_data_extraction():
                return False
            
            # Etapa 8: Verificação final
            if not await self._step_8_verification():
                return False
            
            # Etapa 9: Inicializar servidor
            await self._step_9_start_server()
            
            self._print_success()
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Erro durante processo: {e}")
            return False
        finally:
            self.save_checkpoint()

async def main():
    parser = argparse.ArgumentParser(description="Fast downloader using only new enhanced scripts")
    parser.add_argument('--url', default='https://kprverse.com/',
                       help='URL para baixar (default: https://kprverse.com/)')
    parser.add_argument('--out-dir', type=Path, default='downloaded_site',
                       help='Diretório de saída (default: downloaded_site)')
    parser.add_argument('--resume', action='store_true',
                       help='Retomar download anterior')
    parser.add_argument('--clean-first', action='store_true',
                       help='Limpar diretório antes de iniciar')
    
    args = parser.parse_args()
    
    # Criar downloader e executar
    downloader = FastDownloader(args.url, args.out_dir, args.resume, args.clean_first)
    success = await downloader.run()
    
    if not success:
        sys.exit(1)

if __name__ == '__main__':
    asyncio.run(main())
