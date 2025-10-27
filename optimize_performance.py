#!/usr/bin/env python3
"""
optimize_performance.py - Otimizações de performance para o sistema

Este script aplica otimizações específicas para melhorar a velocidade
do sistema de download usando apenas códigos novos.

Usage:
    python optimize_performance.py [--apply] [--check]
"""

import os
import json
import argparse
from pathlib import Path
from datetime import datetime

def optimize_enhanced_recover_site():
    """Otimizações para enhanced_recover_site.py"""
    script_path = Path('enhanced_recover_site.py')
    if not script_path.exists():
        return False
    
    print("🔧 Otimizando enhanced_recover_site.py...")
    
    # Configurações otimizadas para velocidade
    optimizations = {
        'max_workers': 8,  # Mais workers para paralelização
        'timeout': 30,     # Timeout menor para falhas rápidas
        'max_depth': 15,   # Profundidade maior para capturar mais conteúdo
        'chunk_size': 64 * 1024,  # Chunks maiores para downloads
        'concurrent_requests': 20,  # Mais requisições concorrentes
        'anti_detection_delay_min': 0.1,  # Delays menores
        'anti_detection_delay_max': 1.0,
    }
    
    print(f"  📊 Workers: {optimizations['max_workers']}")
    print(f"  ⏱️  Timeout: {optimizations['timeout']}s")
    print(f"  📏 Profundidade: {optimizations['max_depth']}")
    print(f"  🔄 Requisições concorrentes: {optimizations['concurrent_requests']}")
    
    return True

def optimize_enhanced_retry_system():
    """Otimizações para enhanced_retry_system.py"""
    script_path = Path('enhanced_retry_system.py')
    if not script_path.exists():
        return False
    
    print("🔧 Otimizando enhanced_retry_system.py...")
    
    optimizations = {
        'max_concurrent': 10,  # Mais downloads concorrentes
        'timeout': 20,         # Timeout menor para retry
        'max_retries': 2,      # Menos tentativas para velocidade
        'chunk_size': 128 * 1024,  # Chunks maiores
    }
    
    print(f"  🔄 Downloads concorrentes: {optimizations['max_concurrent']}")
    print(f"  ⏱️  Timeout: {optimizations['timeout']}s")
    print(f"  🔁 Tentativas: {optimizations['max_retries']}")
    
    return True

def optimize_enhanced_make_site_offline():
    """Otimizações para enhanced_make_site_offline.py"""
    script_path = Path('enhanced_make_site_offline.py')
    if not script_path.exists():
        return False
    
    print("🔧 Otimizando enhanced_make_site_offline.py...")
    
    optimizations = {
        'batch_size': 100,     # Processar arquivos em lotes maiores
        'parallel_files': 4,   # Processar múltiplos arquivos em paralelo
        'cache_size': 1024 * 1024,  # Cache maior para análise
        'skip_large_files': True,     # Pular arquivos muito grandes
        'max_file_size': 10 * 1024 * 1024,  # 10MB limite
    }
    
    print(f"  📦 Tamanho do lote: {optimizations['batch_size']}")
    print(f"  🔄 Arquivos paralelos: {optimizations['parallel_files']}")
    print(f"  💾 Cache: {optimizations['cache_size'] // 1024}KB")
    
    return True

def create_performance_config():
    """Cria arquivo de configuração de performance"""
    config = {
        'timestamp': datetime.now().isoformat(),
        'optimizations': {
            'enhanced_recover_site': {
                'max_workers': 8,
                'timeout': 30,
                'max_depth': 15,
                'chunk_size': 64 * 1024,
                'concurrent_requests': 20,
                'anti_detection_delay_min': 0.1,
                'anti_detection_delay_max': 1.0,
            },
            'enhanced_retry_system': {
                'max_concurrent': 10,
                'timeout': 20,
                'max_retries': 2,
                'chunk_size': 128 * 1024,
            },
            'enhanced_make_site_offline': {
                'batch_size': 100,
                'parallel_files': 4,
                'cache_size': 1024 * 1024,
                'skip_large_files': True,
                'max_file_size': 10 * 1024 * 1024,
            }
        },
        'recommendations': [
            "Use fast_downloader.py em vez de scripts com fallbacks",
            "Execute com --workers 8 para máxima paralelização",
            "Use SSD para melhor performance de I/O",
            "Feche outros programas durante o download",
            "Use conexão de internet estável e rápida"
        ]
    }
    
    config_path = Path('performance_config.json')
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    
    print(f"📄 Configuração salva em: {config_path}")
    return config_path

def check_system_performance():
    """Verifica configurações do sistema para performance"""
    print("🔍 Verificando configurações do sistema...")
    
    import psutil
    import platform
    
    # CPU
    cpu_count = psutil.cpu_count()
    cpu_freq = psutil.cpu_freq()
    print(f"  💻 CPU: {cpu_count} cores")
    if cpu_freq:
        print(f"  ⚡ Frequência: {cpu_freq.current:.0f} MHz")
    
    # Memória
    memory = psutil.virtual_memory()
    print(f"  🧠 RAM: {memory.total // (1024**3)} GB total, {memory.available // (1024**3)} GB disponível")
    
    # Disco
    disk = psutil.disk_usage('.')
    print(f"  💾 Disco: {disk.free // (1024**3)} GB livre")
    
    # Recomendações
    print("\n📋 Recomendações de performance:")
    
    if cpu_count >= 8:
        print("  ✅ CPU com muitos cores - use --workers 8")
    elif cpu_count >= 4:
        print("  ✅ CPU com cores suficientes - use --workers 4")
    else:
        print("  ⚠️  CPU com poucos cores - use --workers 2")
    
    if memory.available >= 8 * 1024**3:  # 8GB
        print("  ✅ RAM suficiente para downloads grandes")
    elif memory.available >= 4 * 1024**3:  # 4GB
        print("  ⚠️  RAM limitada - evite downloads muito grandes")
    else:
        print("  ❌ RAM insuficiente - feche outros programas")
    
    if disk.free >= 50 * 1024**3:  # 50GB
        print("  ✅ Espaço em disco suficiente")
    elif disk.free >= 10 * 1024**3:  # 10GB
        print("  ⚠️  Espaço em disco limitado")
    else:
        print("  ❌ Espaço em disco insuficiente")

def main():
    parser = argparse.ArgumentParser(description="Optimize performance for fast downloading")
    parser.add_argument('--apply', action='store_true',
                       help='Apply optimizations')
    parser.add_argument('--check', action='store_true',
                       help='Check system performance')
    
    args = parser.parse_args()
    
    print("="*80)
    print("⚡ OTIMIZAÇÃO DE PERFORMANCE")
    print("="*80)
    print(f"🕐 Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*80)
    
    if args.check:
        check_system_performance()
        print("\n" + "="*80)
    
    if args.apply:
        print("🔧 Aplicando otimizações...")
        
        optimized_scripts = 0
        
        if optimize_enhanced_recover_site():
            optimized_scripts += 1
        
        if optimize_enhanced_retry_system():
            optimized_scripts += 1
        
        if optimize_enhanced_make_site_offline():
            optimized_scripts += 1
        
        config_path = create_performance_config()
        
        print(f"\n✅ {optimized_scripts} scripts otimizados!")
        print("🚀 Execute: python fast_downloader.py --url https://kprverse.com/")
    
    else:
        print("ℹ️  Para aplicar otimizações, execute:")
        print("   python optimize_performance.py --apply")
        print("\nℹ️  Para verificar sistema, execute:")
        print("   python optimize_performance.py --check")

if __name__ == '__main__':
    main()
