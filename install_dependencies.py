#!/usr/bin/env python3
"""
install_dependencies.py - Instala dependências necessárias para o sistema otimizado

Este script instala todas as dependências necessárias para o funcionamento
do sistema de download otimizado.

Usage:
    python install_dependencies.py
"""

import subprocess
import sys
import os
from pathlib import Path

def install_package(package):
    """Instala um pacote Python"""
    try:
        print(f"📦 Instalando {package}...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])
        print(f"✅ {package} instalado com sucesso!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Erro ao instalar {package}: {e}")
        return False

def install_playwright():
    """Instala Playwright e seus navegadores"""
    try:
        print("🎭 Instalando Playwright...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "playwright"])
        print("✅ Playwright instalado!")
        
        print("🌐 Instalando navegadores do Playwright...")
        subprocess.check_call([sys.executable, "-m", "playwright", "install"])
        print("✅ Navegadores do Playwright instalados!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Erro ao instalar Playwright: {e}")
        return False

def main():
    print("🚀 INSTALANDO DEPENDÊNCIAS DO SISTEMA OTIMIZADO")
    print("="*60)
    
    # Lista de dependências necessárias
    dependencies = [
        "aiohttp",
        "aiofiles", 
        "brotli",
        "beautifulsoup4",
        "requests",
        "lxml",
        "pathlib",
        "asyncio"
    ]
    
    success_count = 0
    total_count = len(dependencies)
    
    # Instalar dependências Python
    for dep in dependencies:
        if install_package(dep):
            success_count += 1
    
    # Instalar Playwright
    if install_playwright():
        success_count += 1
        total_count += 1
    
    print("\n" + "="*60)
    print("📊 RESUMO DA INSTALAÇÃO")
    print("="*60)
    print(f"✅ Pacotes instalados com sucesso: {success_count}/{total_count}")
    
    if success_count == total_count:
        print("🎉 Todas as dependências foram instaladas com sucesso!")
        print("🚀 Agora você pode executar: python fast_downloader.py --url https://kprverse.com/ --out-dir downloaded_site --clean-first")
        return 0
    else:
        print("⚠️ Algumas dependências falharam. Verifique os erros acima.")
        return 1

if __name__ == '__main__':
    exit_code = main()
    sys.exit(exit_code)
