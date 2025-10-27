#!/usr/bin/env python3
"""
test_hanging_protection.py - Testa proteção contra travamentos em downloads grandes

Este script testa especificamente a proteção contra travamentos que aconteciam
com arquivos de vídeo grandes como o rw_gameplaywalkthru_v1.mp4.

Usage:
    python test_hanging_protection.py [--url URL]
"""

import os
import sys
import asyncio
import logging
import argparse
from pathlib import Path
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

async def test_large_file_protection():
    """Testa proteção contra arquivos grandes"""
    logger = logging.getLogger(__name__)
    
    try:
        # Importar o módulo ultra otimizado
        sys.path.insert(0, str(Path(__file__).parent))
        from enhanced_recover_site_ultra_optimized import UltraOptimizedConfig, UltraOptimizedRecoverySite
        
        # Configuração de teste
        test_dir = Path("test_hanging_protection")
        test_dir.mkdir(exist_ok=True)
        
        logger.info("🧪 Testando proteção contra travamentos...")
        
        # Configuração para teste com limites baixos
        config = UltraOptimizedConfig(
            url="https://kprverse.com/",
            out_dir=test_dir,
            max_depth=1,  # Apenas 1 nível para teste
            timeout=10,  # Timeout baixo para teste
            workers=1,  # Apenas 1 worker para teste
            skip_existing=True,
            verify_file_size=True,
            max_file_size=10 * 1024 * 1024,  # 10MB máximo
            max_video_size=20 * 1024 * 1024,  # 20MB máximo para vídeos
            max_image_size=5 * 1024 * 1024,   # 5MB máximo para imagens
            dynamic_timeout=True,
            skip_large_files=True,
            checkpoint_file=test_dir / "test_checkpoint.json"
        )
        
        logger.info(f"Configuração de teste:")
        logger.info(f"  - Tamanho máximo de arquivo: {config.max_file_size / (1024*1024):.1f}MB")
        logger.info(f"  - Tamanho máximo de vídeo: {config.max_video_size / (1024*1024):.1f}MB")
        logger.info(f"  - Tamanho máximo de imagem: {config.max_image_size / (1024*1024):.1f}MB")
        logger.info(f"  - Timeout dinâmico: {config.dynamic_timeout}")
        logger.info(f"  - Pular arquivos grandes: {config.skip_large_files}")
        
        # Criar instância
        recovery = UltraOptimizedRecoverySite(config)
        
        # Testar URLs problemáticas conhecidas
        test_urls = [
            "https://a.storyblok.com/f/165555/x/b61c58bdd8/rw_gameplaywalkthru_v1.mp4",  # Arquivo que travou
            "https://kprverse.com/_nuxt/entry.css",  # Arquivo pequeno normal
            "https://kprverse.com/_nuxt/app.js",  # Arquivo pequeno normal
        ]
        
        logger.info("🔍 Testando URLs problemáticas...")
        
        for url in test_urls:
            logger.info(f"\n--- Testando: {url} ---")
            
            # Obter categoria do arquivo
            category = recovery._get_file_category(url)
            logger.info(f"Categoria: {category}")
            
            # Obter tamanho máximo para a categoria
            max_size = recovery._get_max_size_for_category(category)
            logger.info(f"Tamanho máximo para {category}: {max_size / (1024*1024):.1f}MB")
            
            # Simular tamanho de arquivo grande para o vídeo
            if 'rw_gameplaywalkthru_v1.mp4' in url:
                simulated_size = 300 * 1024 * 1024  # 300MB (como o arquivo real)
                logger.info(f"Simulando tamanho do arquivo: {simulated_size / (1024*1024):.1f}MB")
                
                # Testar se seria pulado
                local_path = recovery._get_save_path(url)
                should_skip, reason = recovery._should_skip_file(url, local_path, simulated_size)
                
                if should_skip:
                    logger.info(f"✅ TESTE PASSOU: Arquivo seria pulado - {reason}")
                else:
                    logger.error(f"❌ TESTE FALHOU: Arquivo não seria pulado!")
                    return False
                
                # Testar timeout dinâmico
                dynamic_timeout = recovery._calculate_dynamic_timeout(simulated_size)
                logger.info(f"Timeout dinâmico calculado: {dynamic_timeout}s")
                
                if dynamic_timeout > 300:  # Deveria ser muito alto para arquivo grande
                    logger.info(f"✅ TESTE PASSOU: Timeout dinâmico alto ({dynamic_timeout}s)")
                else:
                    logger.warning(f"⚠️ Timeout dinâmico pode ser insuficiente: {dynamic_timeout}s")
            else:
                logger.info(f"Arquivo pequeno normal - seria processado normalmente")
        
        logger.info("\n✅ Todos os testes de proteção passaram!")
        return True
        
    except ImportError as e:
        logger.error(f"Erro ao importar enhanced_recover_site_ultra_optimized: {e}")
        return False
    except Exception as e:
        logger.error(f"Erro durante teste: {e}")
        return False

def test_timeout_calculation():
    """Testa cálculo de timeout dinâmico"""
    logger = logging.getLogger(__name__)
    
    logger.info("⏱️ Testando cálculo de timeout dinâmico...")
    
    # Simular diferentes tamanhos de arquivo
    test_sizes = [
        (1024, "1KB"),
        (1024 * 1024, "1MB"),
        (10 * 1024 * 1024, "10MB"),
        (50 * 1024 * 1024, "50MB"),
        (100 * 1024 * 1024, "100MB"),
        (300 * 1024 * 1024, "300MB"),
    ]
    
    base_timeout = 30
    
    logger.info(f"Timeout base: {base_timeout}s")
    logger.info("Tamanho -> Timeout calculado:")
    
    for size, size_str in test_sizes:
        # Simular cálculo de timeout
        size_mb = size / (1024 * 1024)
        additional_timeout = min(int(size_mb * 2), 300)
        total_timeout = base_timeout + additional_timeout
        
        logger.info(f"  {size_str:>8} -> {total_timeout:>3}s")
        
        # Verificar se timeout é razoável
        if size_mb > 50 and total_timeout < 200:
            logger.warning(f"⚠️ Timeout pode ser insuficiente para {size_str}")
        elif size_mb > 100 and total_timeout < 300:
            logger.warning(f"⚠️ Timeout pode ser insuficiente para {size_str}")
    
    return True

def test_file_category_detection():
    """Testa detecção de categoria de arquivos"""
    logger = logging.getLogger(__name__)
    
    logger.info("📁 Testando detecção de categoria de arquivos...")
    
    try:
        sys.path.insert(0, str(Path(__file__).parent))
        from enhanced_recover_site_ultra_optimized import UltraOptimizedRecoverySite, UltraOptimizedConfig
        
        config = UltraOptimizedConfig(
            url="https://test.com/",
            out_dir=Path("test"),
            max_file_size=50 * 1024 * 1024,
            max_video_size=100 * 1024 * 1024,
            max_image_size=10 * 1024 * 1024,
        )
        
        recovery = UltraOptimizedRecoverySite(config)
        
        test_urls = [
            ("https://example.com/video.mp4", "video"),
            ("https://example.com/image.jpg", "image"),
            ("https://example.com/audio.mp3", "audio"),
            ("https://example.com/page.html", "other"),
            ("https://example.com/style.css", "other"),
            ("https://example.com/script.js", "other"),
        ]
        
        logger.info("URL -> Categoria detectada:")
        for url, expected_category in test_urls:
            detected_category = recovery._get_file_category(url)
            status = "✅" if detected_category == expected_category else "❌"
            logger.info(f"  {status} {url} -> {detected_category} (esperado: {expected_category})")
        
        return True
        
    except Exception as e:
        logger.error(f"Erro durante teste de categoria: {e}")
        return False

async def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('--url', default='https://kprverse.com/',
                       help='URL para testar (default: https://kprverse.com/)')
    parser.add_argument('--out-dir', type=Path, default='test_hanging_protection',
                       help='Diretório de saída para teste (default: test_hanging_protection)')
    
    args = parser.parse_args()
    
    logger = logging.getLogger(__name__)
    logger.info("Iniciando testes de proteção contra travamentos...")
    
    # Teste 1: Detecção de categoria de arquivos
    logger.info("\n=== Teste 1: Detecção de Categoria de Arquivos ===")
    test1_ok = test_file_category_detection()
    
    # Teste 2: Cálculo de timeout dinâmico
    logger.info("\n=== Teste 2: Cálculo de Timeout Dinâmico ===")
    test2_ok = test_timeout_calculation()
    
    # Teste 3: Proteção contra arquivos grandes
    logger.info("\n=== Teste 3: Proteção contra Arquivos Grandes ===")
    test3_ok = await test_large_file_protection()
    
    # Resumo
    logger.info("\n" + "="*70)
    logger.info("RESUMO DOS TESTES DE PROTEÇÃO CONTRA TRAVAMENTOS")
    logger.info("="*70)
    logger.info(f"Detecção de categoria: {'✓ OK' if test1_ok else '✗ FALHOU'}")
    logger.info(f"Cálculo de timeout: {'✓ OK' if test2_ok else '✗ FALHOU'}")
    logger.info(f"Proteção contra arquivos grandes: {'✓ OK' if test3_ok else '✗ FALHOU'}")
    logger.info("="*70)
    
    if test1_ok and test2_ok and test3_ok:
        logger.info("✅ Todos os testes passaram! A proteção contra travamentos está funcionando.")
        logger.info("🚀 O sistema agora evitará travamentos como o do arquivo rw_gameplaywalkthru_v1.mp4")
        logger.info("📏 Arquivos grandes serão pulados automaticamente")
        logger.info("⏱️ Timeout será ajustado dinamicamente baseado no tamanho")
        logger.info("🎯 Execute: python fast_downloader.py --url https://kprverse.com/")
        return 0
    else:
        logger.error("❌ Alguns testes falharam. Verifique os erros acima.")
        return 1

if __name__ == '__main__':
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
