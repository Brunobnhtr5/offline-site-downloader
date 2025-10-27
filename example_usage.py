#!/usr/bin/env python3
"""
example_usage.py - Exemplos de uso do sistema de download offline

Este script demonstra diferentes cenários de uso do sistema de download offline.
"""

import subprocess
import sys
from pathlib import Path

def run_command(cmd, description):
    """Executa um comando e mostra o resultado"""
    print(f"\n{'='*60}")
    print(f"EXEMPLO: {description}")
    print(f"{'='*60}")
    print(f"Comando: {' '.join(cmd)}")
    print(f"{'='*60}")
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        print("✅ Sucesso!")
        if result.stdout:
            print("Saída:", result.stdout[:500] + "..." if len(result.stdout) > 500 else result.stdout)
    except subprocess.CalledProcessError as e:
        print("❌ Erro!")
        print("Código de saída:", e.returncode)
        if e.stderr:
            print("Erro:", e.stderr[:500] + "..." if len(e.stderr) > 500 else e.stderr)
    except FileNotFoundError:
        print("❌ Script não encontrado. Certifique-se de que todos os scripts estão no diretório atual.")

def main():
    """Executa exemplos de uso"""
    
    print("🚀 EXEMPLOS DE USO DO SISTEMA DE DOWNLOAD OFFLINE")
    print("="*60)
    
    # Verificar se os scripts existem
    required_scripts = [
        'enhanced_recover_site.py',
        'enhanced_make_site_offline.py', 
        'enhanced_build_story_cache.py',
        'local_server_offline.py',
        'run_offline_download.py',
        'offline_downloader_gui.py'
    ]
    
    missing_scripts = []
    for script in required_scripts:
        if not Path(script).exists():
            missing_scripts.append(script)
    
    if missing_scripts:
        print(f"❌ Scripts faltando: {', '.join(missing_scripts)}")
        print("Certifique-se de que todos os scripts estão no diretório atual.")
        return
    
    print("✅ Todos os scripts encontrados!")
    
    # Exemplo 1: Download básico
    run_command([
        sys.executable, 'enhanced_recover_site.py',
        'https://httpbin.org/html',
        '--out-dir', 'example_basic',
        '--max-depth', '2'
    ], "Download básico de um site simples")
    
    # Exemplo 2: Download com anti-detecção
    run_command([
        sys.executable, 'enhanced_recover_site.py',
        'https://httpbin.org/html',
        '--out-dir', 'example_anti_detection',
        '--anti-detection',
        '--random-delays',
        # robots.txt handling removed
    ], "Download com técnicas anti-detecção")
    
    # Exemplo 3: Processamento offline
    run_command([
        sys.executable, 'enhanced_make_site_offline.py',
        '--root', 'example_basic',
        '--site-base', 'https://httpbin.org/html',
        '--apply',
        '--remove-tracking',
        '--download-fonts',
        '--download-cdn-libs'
    ], "Processamento offline completo")
    
    # Exemplo 4: Extração de dados
    run_command([
        sys.executable, 'enhanced_build_story_cache.py',
        '--root', 'example_basic',
        '--out', 'example_cache',
        '--payload-var', 'window.__NUXT__',
        '--story-key', 'full_slug',
        '--fallback-playwright'
    ], "Extração de dados dinâmicos")
    
    # Exemplo 5: Servidor offline
    run_command([
        sys.executable, 'local_server_offline.py',
        '--root', 'example_basic',
        '--port', '8080',
        '--spa-mode',
        '--log-requests'
    ], "Servidor offline (executará em background)")
    
    # Exemplo 6: Script mestre - uso básico
    run_command([
        sys.executable, 'run_offline_download.py',
        'https://httpbin.org/html',
        '--out-dir', 'example_master',
        '--deep',
        '--full-offline',
        '--extract-data'
    ], "Script mestre - processo completo")
    
    # Exemplo 7: Script mestre - uso avançado
    run_command([
        sys.executable, 'run_offline_download.py',
        'https://httpbin.org/html',
        '--out-dir', 'example_advanced',
        '--deep',
        '--full-offline',
        '--anti-detection',
        '--extract-data',
        '--start-server',
        '--server-port', '8081',
        '--clean'
    ], "Script mestre - uso avançado com servidor")
    
    print(f"\n{'='*60}")
    print("🎉 EXEMPLOS CONCLUÍDOS!")
    print(f"{'='*60}")
    print("\nPara usar a interface gráfica, execute:")
    print("python offline_downloader_gui.py")
    print("\nPara mais informações, consulte o README.md")

if __name__ == '__main__':
    main()
