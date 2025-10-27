#!/usr/bin/env python3
"""
safe_download.py - Script seguro para download de sites com tratamento de erros

Este script executa o processo de download de forma segura, com:
- Verificação prévia de dependências
- Limpeza automática de conflitos
- Tratamento robusto de erros
- Logs detalhados
- Recuperação automática de falhas

Usage:
    python safe_download.py [--url URL] [--out-dir DIR] [--clean-first]
"""

import os
import sys
import asyncio
import logging
import argparse
import subprocess
from pathlib import Path
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('safe_download.log', encoding='utf-8')
    ]
)

class SafeDownloader:
    """Downloader seguro com tratamento de erros"""
    
    def __init__(self, url: str, out_dir: Path, clean_first: bool = False):
        self.url = url
        self.out_dir = Path(out_dir)
        self.clean_first = clean_first
        self.logger = logging.getLogger(__name__)
        self.script_dir = Path(__file__).parent
        
    async def run(self) -> bool:
        """Executa o processo completo de download"""
        try:
            self.logger.info("Iniciando processo seguro de download...")
            self.logger.info(f"URL: {self.url}")
            self.logger.info(f"Diretório de saída: {self.out_dir}")
            
            # Etapa 1: Verificações prévias
            if not await self._pre_checks():
                return False
            
            # Etapa 2: Limpeza (se solicitada)
            if self.clean_first:
                if not await self._clean_directory():
                    return False
            
            # Etapa 3: Download principal
            if not await self._download_site():
                return False
            
            # Etapa 4: Processamento offline
            if not await self._process_offline():
                return False
            
            # Etapa 5: Verificação final
            if not await self._verify_results():
                return False
            
            self.logger.info("Processo concluído com sucesso!")
            return True
            
        except Exception as e:
            self.logger.error(f"Erro durante processo: {e}")
            return False
    
    async def _pre_checks(self) -> bool:
        """Verificações prévias"""
        self.logger.info("Executando verificações prévias...")
        
        # Verificar se os scripts existem
        required_scripts = [
            'enhanced_recover_site.py',
            'enhanced_make_site_offline.py',
            'enhanced_build_story_cache.py'
        ]
        
        for script in required_scripts:
            script_path = self.script_dir / script
            if not script_path.exists():
                self.logger.error(f"Script não encontrado: {script}")
                return False
        
        # Verificar permissões de escrita
        try:
            test_file = self.out_dir / 'test_permission.tmp'
            self.out_dir.mkdir(parents=True, exist_ok=True)
            test_file.write_text('test')
            test_file.unlink()
        except Exception as e:
            self.logger.error(f"Sem permissão de escrita em {self.out_dir}: {e}")
            return False
        
        self.logger.info("Verificações prévias concluídas com sucesso!")
        return True
    
    async def _clean_directory(self) -> bool:
        """Limpa o diretório de saída"""
        self.logger.info("Limpando diretório de saída...")
        
        try:
            # Executar script de limpeza
            clean_script = self.script_dir / 'clean_download_directory.py'
            if clean_script.exists():
                cmd = [sys.executable, str(clean_script), '--dir', str(self.out_dir), '--force']
                result = subprocess.run(cmd, capture_output=True, text=True)
                
                if result.returncode == 0:
                    self.logger.info("Limpeza concluída com sucesso!")
                    return True
                else:
                    self.logger.warning(f"Limpeza falhou: {result.stderr}")
                    return False
            else:
                self.logger.warning("Script de limpeza não encontrado, pulando...")
                return True
                
        except Exception as e:
            self.logger.error(f"Erro durante limpeza: {e}")
            return False
    
    async def _download_site(self) -> bool:
        """Executa o download do site"""
        self.logger.info("Iniciando download do site...")
        
        try:
            # Usar enhanced_recover_site.py diretamente
            download_script = self.script_dir / 'enhanced_recover_site.py'
            cmd = [
                sys.executable, str(download_script),
                self.url,
                '--out-dir', str(self.out_dir / 'downloaded'),
                '--max-depth', '10',
                '--timeout', '60',
                '--workers', '2',
                '--anti-detection',
                '--random-delays',
                '--capture-iframes',
                '--capture-service-workers'
            ]
            
            self.logger.info(f"Executando: {' '.join(cmd)}")
            
            # Executar com timeout
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            # Aguardar conclusão com timeout
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(), 
                    timeout=1800  # 30 minutos
                )
                
                if process.returncode == 0:
                    self.logger.info("Download concluído com sucesso!")
                    return True
                else:
                    self.logger.error(f"Download falhou (código {process.returncode})")
                    self.logger.error(f"Erro: {stderr.decode()}")
                    return False
                    
            except asyncio.TimeoutError:
                self.logger.error("Download excedeu tempo limite (30 minutos)")
                process.kill()
                return False
                
        except Exception as e:
            self.logger.error(f"Erro durante download: {e}")
            return False
    
    async def _process_offline(self) -> bool:
        """Processa o site para uso offline"""
        self.logger.info("Processando site para uso offline...")
        
        try:
            # Usar enhanced_make_site_offline.py
            offline_script = self.script_dir / 'enhanced_make_site_offline.py'
            cmd = [
                sys.executable, str(offline_script),
                '--root', str(self.out_dir / 'downloaded'),
                '--site-base', self.url,
                '--apply',
                '--remove-tracking',
                '--download-fonts',
                '--download-cdn-libs',
                '--remove-dead-links',
                '--verify-patch',
                '--report', str(self.out_dir / 'offline_report.json')
            ]
            
            self.logger.info(f"Executando: {' '.join(cmd)}")
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=600)
            
            if process.returncode == 0:
                self.logger.info("Processamento offline concluído com sucesso!")
                return True
            else:
                self.logger.error(f"Processamento offline falhou (código {process.returncode})")
                self.logger.error(f"Erro: {stderr.decode()}")
                return False
                
        except Exception as e:
            self.logger.error(f"Erro durante processamento offline: {e}")
            return False
    
    async def _verify_results(self) -> bool:
        """Verifica se os resultados estão corretos"""
        self.logger.info("Verificando resultados...")
        
        downloaded_dir = self.out_dir / 'downloaded'
        
        if not downloaded_dir.exists():
            self.logger.error("Diretório de download não existe!")
            return False
        
        # Verificar se há arquivos
        files = list(downloaded_dir.rglob('*'))
        if not files:
            self.logger.error("Nenhum arquivo foi baixado!")
            return False
        
        # Verificar se há index.html
        index_file = downloaded_dir / 'index.html'
        if not index_file.exists():
            self.logger.warning("index.html não encontrado na raiz")
        
        self.logger.info(f"Verificação concluída! {len(files)} arquivos encontrados.")
        return True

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
    downloader = SafeDownloader(args.url, args.out_dir, args.clean_first)
    success = await downloader.run()
    
    if success:
        print("\n✓ Download concluído com sucesso!")
        print(f"Arquivos salvos em: {args.out_dir}")
    else:
        print("\n✗ Download falhou. Verifique os logs para detalhes.")
        sys.exit(1)

if __name__ == '__main__':
    asyncio.run(main())
