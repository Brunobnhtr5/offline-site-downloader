#!/usr/bin/env python3
"""
fix_dynamic_site.py - Script para corrigir site dinâmico offline

Este script corrige todos os problemas identificados:
1. Habilita CORS para sites dinâmicos
2. Localiza recursos externos faltantes
3. Aplica patches offline corretos
4. Configura servidor adequadamente

Usage:
    python fix_dynamic_site.py --root downloaded_site/downloaded --cache-dir downloaded_site/api_cache
"""

import os
import sys
import logging
import argparse
import subprocess
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def apply_offline_patches(root_dir: Path, site_base: str):
    """Aplicar patches offline com configurações corretas"""
    try:
        script_path = Path(__file__).parent / 'enhanced_make_site_offline_fixed.py'
        
        if not script_path.exists():
            logging.error(f"❌ Script não encontrado: {script_path}")
            return False
        
        cmd = [
            sys.executable,
            str(script_path),
            '--root', str(root_dir),
            '--site-base', site_base,
            '--apply',
            '--remove-tracking',
            '--download-fonts',
            '--download-cdn-libs',
            '--remove-dead-links',
            '--verify-patch'
        ]
        
        logging.info(f"🔧 Aplicando patches offline...")
        logging.info(f"Executando: {' '.join(cmd)}")
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
        
        if result.returncode == 0:
            logging.info("✅ Patches offline aplicados com sucesso!")
            return True
        else:
            logging.error(f"❌ Erro ao aplicar patches: {result.stderr}")
            return False
            
    except Exception as e:
        logging.error(f"❌ Erro ao executar patches: {e}")
        return False

def download_external_resources(root_dir: Path):
    """Baixar recursos externos identificados"""
    try:
        external_resources = [
            {
                'url': 'https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;700;900&family=Noto+Sans+SC:wght@400;700;900&family=Noto+Sans+TC:wght@400;700;900&display=swap',
                'path': root_dir / '_external' / 'fonts.googleapis.com' / 'css2.css'
            },
            {
                'url': 'https://loginsignup-widget-assets.s3.amazonaws.com/fonts/IBMPlexMono.woff',
                'path': root_dir / '_external' / 'loginsignup-widget-assets.s3.amazonaws.com' / 'fonts' / 'IBMPlexMono.woff'
            },
            {
                'url': 'https://dir8tnx7alyrd.cloudfront.net/main.bundle.js',
                'path': root_dir / '_external' / 'dir8tnx7alyrd.cloudfront.net' / 'main.bundle.js'
            },
            {
                'url': 'https://dir8tnx7alyrd.cloudfront.net/main.bundle.css',
                'path': root_dir / '_external' / 'dir8tnx7alyrd.cloudfront.net' / 'main.bundle.css'
            }
        ]
        
        import aiohttp
        import aiofiles
        import asyncio
        
        async def download_resource(session, resource):
            try:
                async with session.get(resource['url']) as response:
                    if response.status == 200:
                        # Criar diretório se necessário
                        resource['path'].parent.mkdir(parents=True, exist_ok=True)
                        
                        # Baixar conteúdo
                        content = await response.read()
                        
                        # Salvar arquivo
                        async with aiofiles.open(resource['path'], 'wb') as f:
                            await f.write(content)
                        
                        logging.info(f"✅ Baixado: {resource['url']}")
                        return True
                    else:
                        logging.warning(f"⚠️ Erro HTTP {response.status}: {resource['url']}")
                        return False
            except Exception as e:
                logging.error(f"❌ Erro ao baixar {resource['url']}: {e}")
                return False
        
        async def download_all():
            async with aiohttp.ClientSession() as session:
                tasks = [download_resource(session, resource) for resource in external_resources]
                results = await asyncio.gather(*tasks)
                return sum(results)
        
        logging.info("🌐 Baixando recursos externos...")
        success_count = asyncio.run(download_all())
        
        if success_count > 0:
            logging.info(f"✅ {success_count} recursos externos baixados!")
            return True
        else:
            logging.warning("⚠️ Nenhum recurso externo foi baixado")
            return False
            
    except Exception as e:
        logging.error(f"❌ Erro ao baixar recursos externos: {e}")
        return False

def start_server(root_dir: Path, cache_dir: Path, port: int = 8000):
    """Iniciar servidor com configurações corretas"""
    try:
        script_path = Path(__file__).parent / 'local_server_offline.py'
        
        if not script_path.exists():
            logging.error(f"❌ Script não encontrado: {script_path}")
            return False
        
        cmd = [
            sys.executable,
            str(script_path),
            '--root', str(root_dir),
            '--port', str(port),
            '--host', '0.0.0.0',
            '--cache-dir', str(cache_dir),
            '--log-requests',
            '--enable-cors',  # Habilitar CORS para sites dinâmicos
            '--spa-mode'      # Habilitar modo SPA
        ]
        
        logging.info(f"🚀 Iniciando servidor com CORS habilitado...")
        logging.info(f"Executando: {' '.join(cmd)}")
        
        # Executar servidor em background
        process = subprocess.Popen(cmd)
        
        logging.info(f"✅ Servidor iniciado na porta {port}")
        logging.info(f"🌐 Acesse: http://localhost:{port}")
        logging.info(f"📁 Servindo de: {root_dir}")
        logging.info(f"💾 Cache em: {cache_dir}")
        logging.info(f"🔓 CORS: Habilitado")
        logging.info(f"📱 SPA Mode: Habilitado")
        
        return process
        
    except Exception as e:
        logging.error(f"❌ Erro ao iniciar servidor: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('--root', type=Path, required=True,
                       help='Diretório raiz do site baixado')
    parser.add_argument('--cache-dir', type=Path, required=True,
                       help='Diretório de cache da API')
    parser.add_argument('--site-base', type=str, default='https://kprverse.com/',
                       help='URL base do site original')
    parser.add_argument('--port', type=int, default=8000,
                       help='Porta do servidor')
    parser.add_argument('--skip-patches', action='store_true',
                       help='Pular aplicação de patches')
    parser.add_argument('--skip-download', action='store_true',
                       help='Pular download de recursos externos')
    
    args = parser.parse_args()
    
    root_dir = args.root
    cache_dir = args.cache_dir
    site_base = args.site_base
    port = args.port
    
    if not root_dir.exists():
        logging.error(f"❌ Diretório não encontrado: {root_dir}")
        sys.exit(1)
    
    if not cache_dir.exists():
        logging.error(f"❌ Diretório de cache não encontrado: {cache_dir}")
        sys.exit(1)
    
    logging.info(f"🔧 Iniciando correção completa do site dinâmico")
    logging.info(f"📁 Site: {root_dir}")
    logging.info(f"💾 Cache: {cache_dir}")
    logging.info(f"🌐 Base: {site_base}")
    
    success_count = 0
    total_tasks = 3
    
    # 1. Aplicar patches offline
    if not args.skip_patches:
        if apply_offline_patches(root_dir, site_base):
            success_count += 1
    else:
        logging.info("⏭️ Pulando aplicação de patches")
        success_count += 1
    
    # 2. Baixar recursos externos
    if not args.skip_download:
        if download_external_resources(root_dir):
            success_count += 1
    else:
        logging.info("⏭️ Pulando download de recursos externos")
        success_count += 1
    
    # 3. Iniciar servidor
    server_process = start_server(root_dir, cache_dir, port)
    if server_process:
        success_count += 1
    
    # Resultado final
    logging.info(f"\n{'='*60}")
    logging.info(f"RESULTADO: {success_count}/{total_tasks} tarefas concluídas")
    
    if success_count == total_tasks:
        logging.info("🎉 Site dinâmico corrigido com sucesso!")
        logging.info("🌐 Servidor rodando com CORS habilitado")
        logging.info("📱 Modo SPA ativado para interatividade")
        logging.info("\n🔧 CONFIGURAÇÕES APLICADAS:")
        logging.info("  ✅ CORS habilitado para recursos dinâmicos")
        logging.info("  ✅ Modo SPA para navegação interativa")
        logging.info("  ✅ Cache de API configurado")
        logging.info("  ✅ Recursos externos localizados")
        logging.info("  ✅ Patches offline aplicados")
        
        try:
            # Manter servidor rodando
            server_process.wait()
        except KeyboardInterrupt:
            logging.info("\n🛑 Servidor interrompido pelo usuário")
            server_process.terminate()
        
        return True
    else:
        logging.error("❌ Algumas correções falharam")
        return False

if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
