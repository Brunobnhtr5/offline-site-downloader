#!/usr/bin/env python3
"""
Script para instalar todas as dependências necessárias para o projeto offline downloader

Este script instala todas as bibliotecas Python necessárias para executar:
- Downloaders offline
- Servidores locais
- Processamento de sites dinâmicos
- Cache de API
- Correção de sites offline

Usage:
    python install_all_dependencies.py
"""

import subprocess
import sys
import os
from pathlib import Path

def run_command(command, description):
    """Executa um comando e mostra o resultado"""
    print(f"\n{'='*60}")
    print(f"🔧 {description}")
    print(f"{'='*60}")
    print(f"Executando: {command}")
    
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True)
        
        if result.returncode == 0:
            print(f"✅ Sucesso: {description}")
            if result.stdout.strip():
                print(f"Output: {result.stdout.strip()}")
        else:
            print(f"❌ Erro: {description}")
            print(f"Erro: {result.stderr.strip()}")
            return False
            
    except Exception as e:
        print(f"❌ Exceção ao executar {description}: {e}")
        return False
    
    return True

def install_pip_packages():
    """Instala pacotes Python via pip"""
    packages = [
        # Bibliotecas básicas para download
        "requests",
        "urllib3",
        "beautifulsoup4",
        "lxml",
        "html5lib",
        
        # Bibliotecas assíncronas
        "aiohttp",
        "aiofiles",
        "asyncio",
        
        # Processamento de dados
        "json5",
        "yaml",
        "toml",
        
        # Servidor web
        "flask",
        "fastapi",
        "uvicorn",
        
        # Utilitários
        "tqdm",
        "colorama",
        "click",
        "pathlib",
        
        # Processamento de arquivos
        "pillow",
        "python-magic",
        
        # Cache e storage
        "redis",
        "sqlite3",
        
        # Validação e parsing
        "jsonschema",
        "marshmallow",
        
        # Logging e debugging
        "loguru",
        "rich",
        
        # Network e proxy
        "httpx",
        "websockets",
        
        # Compressão
        "gzip",
        "zipfile",
        
        # Sistema
        "psutil",
        "watchdog",
        
        # Desenvolvimento
        "pytest",
        "black",
        "flake8"
    ]
    
    print(f"\n📦 Instalando {len(packages)} pacotes Python...")
    
    success_count = 0
    for package in packages:
        if run_command(f"pip install {package}", f"Instalando {package}"):
            success_count += 1
    
    print(f"\n📊 Resultado: {success_count}/{len(packages)} pacotes instalados com sucesso")
    return success_count == len(packages)

def install_system_dependencies():
    """Instala dependências do sistema (Windows)"""
    print(f"\n🖥️ Verificando dependências do sistema...")
    
    # Verificar se Python está instalado
    if not run_command("python --version", "Verificando Python"):
        print("❌ Python não encontrado! Instale Python primeiro.")
        return False
    
    # Verificar se pip está instalado
    if not run_command("pip --version", "Verificando pip"):
        print("❌ pip não encontrado! Instale pip primeiro.")
        return False
    
    return True

def create_requirements_file():
    """Cria arquivo requirements.txt com todas as dependências"""
    requirements = """# Dependências para Offline Downloader
# Bibliotecas básicas
requests>=2.28.0
urllib3>=1.26.0
beautifulsoup4>=4.11.0
lxml>=4.9.0
html5lib>=1.1

# Bibliotecas assíncronas
aiohttp>=3.8.0
aiofiles>=23.0.0

# Processamento de dados
pyyaml>=6.0
toml>=0.10.0

# Servidor web
flask>=2.2.0
fastapi>=0.95.0
uvicorn>=0.20.0

# Utilitários
tqdm>=4.64.0
colorama>=0.4.6
click>=8.1.0

# Processamento de imagens
pillow>=9.5.0

# Cache e storage
redis>=4.5.0

# Validação
jsonschema>=4.17.0

# Logging
loguru>=0.7.0
rich>=13.0.0

# Network
httpx>=0.24.0
websockets>=11.0.0

# Sistema
psutil>=5.9.0
watchdog>=3.0.0

# Desenvolvimento
pytest>=7.3.0
black>=23.0.0
flake8>=6.0.0
"""
    
    try:
        with open("requirements.txt", "w", encoding="utf-8") as f:
            f.write(requirements)
        print("✅ Arquivo requirements.txt criado com sucesso")
        return True
    except Exception as e:
        print(f"❌ Erro ao criar requirements.txt: {e}")
        return False

def verify_installation():
    """Verifica se a instalação foi bem-sucedida"""
    print(f"\n🔍 Verificando instalação...")
    
    test_imports = [
        ("requests", "Biblioteca de requisições HTTP"),
        ("aiohttp", "Biblioteca HTTP assíncrona"),
        ("aiofiles", "Biblioteca de arquivos assíncrona"),
        ("beautifulsoup4", "Parser HTML"),
        ("flask", "Framework web"),
        ("tqdm", "Barra de progresso"),
        ("colorama", "Cores no terminal"),
        ("pillow", "Processamento de imagens"),
        ("psutil", "Informações do sistema"),
        ("loguru", "Sistema de logging")
    ]
    
    success_count = 0
    for module, description in test_imports:
        try:
            __import__(module)
            print(f"✅ {description}: OK")
            success_count += 1
        except ImportError:
            print(f"❌ {description}: FALHOU")
    
    print(f"\n📊 Verificação: {success_count}/{len(test_imports)} bibliotecas funcionando")
    return success_count == len(test_imports)

def main():
    """Função principal"""
    print("🚀 INSTALADOR DE DEPENDÊNCIAS - OFFLINE DOWNLOADER")
    print("="*60)
    print("Este script instalará todas as bibliotecas necessárias")
    print("para executar o sistema de download offline.")
    print("="*60)
    
    # Verificar dependências do sistema
    if not install_system_dependencies():
        print("\n❌ Falha na verificação do sistema. Abortando.")
        return False
    
    # Criar arquivo requirements.txt
    create_requirements_file()
    
    # Instalar pacotes Python
    if not install_pip_packages():
        print("\n⚠️ Alguns pacotes falharam na instalação.")
        print("Tentando instalar via requirements.txt...")
        
        if run_command("pip install -r requirements.txt", "Instalando via requirements.txt"):
            print("✅ Instalação via requirements.txt bem-sucedida!")
        else:
            print("❌ Falha na instalação via requirements.txt")
    
    # Verificar instalação
    if verify_installation():
        print("\n🎉 INSTALAÇÃO CONCLUÍDA COM SUCESSO!")
        print("="*60)
        print("✅ Todas as dependências foram instaladas")
        print("✅ Sistema pronto para uso")
        print("="*60)
        print("\n📋 PRÓXIMOS PASSOS:")
        print("1. Execute: python fix_dynamic_site.py --root downloaded_site/downloaded --cache-dir downloaded_site/api_cache")
        print("2. Acesse: http://localhost:8000")
        print("3. O site deve funcionar corretamente!")
        return True
    else:
        print("\n⚠️ INSTALAÇÃO PARCIALMENTE CONCLUÍDA")
        print("Algumas bibliotecas podem não estar funcionando.")
        print("Verifique os erros acima e tente instalar manualmente.")
        return False

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n🛑 Instalação interrompida pelo usuário")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Erro inesperado: {e}")
        sys.exit(1)
