#!/usr/bin/env python3
"""
test_download.py - Script de teste para verificar se o download está funcionando

Este script testa o processo de download de forma controlada para identificar
e resolver problemas antes de executar o download completo.

Usage:
    python test_download.py [--url URL] [--out-dir DIR]
"""

import os
import sys
import asyncio
import logging
import argparse
from pathlib import Path
from urllib.parse import urlparse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

async def test_enhanced_recover():
    """Testa o enhanced_recover_site.py com uma URL simples"""
    logger = logging.getLogger(__name__)
    
    try:
        # Importar o módulo enhanced_recover_site
        sys.path.insert(0, str(Path(__file__).parent))
        from enhanced_recover_site import EnhancedRecoveryConfig, EnhancedRecoverySite
        
        # Configuração de teste
        config = EnhancedRecoveryConfig(
            url="https://kprverse.com/",
            out_dir=Path("test_download"),
            max_depth=1,  # Apenas 1 nível para teste
            timeout=30,
            workers=1,  # Apenas 1 worker para teste
            anti_detection=True,
            random_delays=True
        )
        
        logger.info("Iniciando teste de download...")
        logger.info(f"URL: {config.url}")
        logger.info(f"Diretório de saída: {config.out_dir}")
        
        # Criar instância e executar
        recovery = EnhancedRecoverySite(config)
        await recovery.recover()
        
        # Verificar resultados
        if config.out_dir.exists():
            files = list(config.out_dir.rglob('*'))
            logger.info(f"Download concluído! {len(files)} arquivos baixados.")
            
            # Listar alguns arquivos para verificação
            for file in files[:10]:  # Mostrar apenas os primeiros 10
                if file.is_file():
                    logger.info(f"  - {file.relative_to(config.out_dir)}")
            
            if len(files) > 10:
                logger.info(f"  ... e mais {len(files) - 10} arquivos")
            
            return True
        else:
            logger.error("Diretório de saída não foi criado!")
            return False
            
    except ImportError as e:
        logger.error(f"Erro ao importar enhanced_recover_site: {e}")
        return False
    except Exception as e:
        logger.error(f"Erro durante teste: {e}")
        return False

def test_directory_permissions():
    """Testa permissões de diretório"""
    logger = logging.getLogger(__name__)
    
    test_dir = Path("test_permissions")
    
    try:
        # Criar diretório de teste
        test_dir.mkdir(exist_ok=True)
        logger.info(f"Diretório criado: {test_dir}")
        
        # Testar criação de arquivo
        test_file = test_dir / "test.txt"
        with open(test_file, 'w') as f:
            f.write("teste de permissão")
        logger.info(f"Arquivo criado: {test_file}")
        
        # Testar criação de subdiretório
        subdir = test_dir / "subdir"
        subdir.mkdir(exist_ok=True)
        logger.info(f"Subdiretório criado: {subdir}")
        
        # Testar criação de arquivo em subdiretório
        subfile = subdir / "subfile.txt"
        with open(subfile, 'w') as f:
            f.write("teste em subdiretório")
        logger.info(f"Arquivo em subdiretório criado: {subfile}")
        
        # Limpar
        import shutil
        shutil.rmtree(test_dir)
        logger.info("Teste de permissões concluído com sucesso!")
        return True
        
    except PermissionError as e:
        logger.error(f"Erro de permissão: {e}")
        return False
    except Exception as e:
        logger.error(f"Erro durante teste de permissões: {e}")
        return False

def test_script_dependencies():
    """Testa se todos os scripts necessários existem"""
    logger = logging.getLogger(__name__)
    
    script_dir = Path(__file__).parent
    required_scripts = [
        'enhanced_recover_site.py',
        'enhanced_make_site_offline.py',
        'enhanced_build_story_cache.py',
        'local_server_offline.py'
    ]
    
    missing_scripts = []
    
    for script in required_scripts:
        script_path = script_dir / script
        if script_path.exists():
            logger.info(f"✓ {script} encontrado")
        else:
            logger.error(f"✗ {script} não encontrado")
            missing_scripts.append(script)
    
    if missing_scripts:
        logger.error(f"Scripts ausentes: {missing_scripts}")
        return False
    else:
        logger.info("Todos os scripts necessários foram encontrados!")
        return True

async def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('--url', default='https://kprverse.com/',
                       help='URL para testar (default: https://kprverse.com/)')
    parser.add_argument('--out-dir', type=Path, default='test_download',
                       help='Diretório de saída para teste (default: test_download)')
    parser.add_argument('--skip-download', action='store_true',
                       help='Pular teste de download, apenas verificar dependências')
    
    args = parser.parse_args()
    
    logger = logging.getLogger(__name__)
    logger.info("Iniciando testes do sistema de download...")
    
    # Teste 1: Verificar dependências
    logger.info("\n=== Teste 1: Verificando dependências ===")
    deps_ok = test_script_dependencies()
    
    # Teste 2: Verificar permissões
    logger.info("\n=== Teste 2: Verificando permissões ===")
    perms_ok = test_directory_permissions()
    
    # Teste 3: Download (se não for pulado)
    download_ok = True
    if not args.skip_download:
        logger.info("\n=== Teste 3: Testando download ===")
        download_ok = await test_enhanced_recover()
    
    # Resumo
    logger.info("\n" + "="*60)
    logger.info("RESUMO DOS TESTES")
    logger.info("="*60)
    logger.info(f"Dependências: {'✓ OK' if deps_ok else '✗ FALHOU'}")
    logger.info(f"Permissões: {'✓ OK' if perms_ok else '✗ FALHOU'}")
    if not args.skip_download:
        logger.info(f"Download: {'✓ OK' if download_ok else '✗ FALHOU'}")
    logger.info("="*60)
    
    if deps_ok and perms_ok and download_ok:
        logger.info("Todos os testes passaram! O sistema está funcionando.")
        return 0
    else:
        logger.error("Alguns testes falharam. Verifique os erros acima.")
        return 1

if __name__ == '__main__':
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
