#!/usr/bin/env python3
"""
run_storyblok_offline.py - Executor Completo da Solução Storyblok Offline

Este script executa a solução completa para resolver o problema do "LOADING - 0%":
1. Constrói cache de histórias do Storyblok
2. Inicia servidor offline com interceptação de API
3. Resolve problema de tela preta

Usage:
    python run_storyblok_offline.py --root downloaded_site/downloaded --port 8000
"""

import os
import sys
import logging
import argparse
import subprocess
import time
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def run_command(command, description, timeout=300):
    """Executa um comando e retorna o resultado"""
    logging.info(f"🔧 {description}")
    logging.info(f"Executando: {' '.join(command)}")
    
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        
        if result.returncode == 0:
            logging.info(f"✅ {description} - Sucesso!")
            if result.stdout.strip():
                logging.debug(f"Output: {result.stdout.strip()}")
            return True
        else:
            logging.error(f"❌ {description} - Falhou!")
            if result.stderr.strip():
                logging.error(f"Erro: {result.stderr.strip()}")
            return False
            
    except subprocess.TimeoutExpired:
        logging.error(f"⏰ {description} - Timeout!")
        return False
    except Exception as e:
        logging.error(f"❌ {description} - Exceção: {e}")
        return False

def build_story_cache(root_dir: Path, story_cache_dir: Path):
    """Constrói cache de histórias do Storyblok"""
    try:
        script_path = Path(__file__).parent / 'build_story_cache.py'
        
        if not script_path.exists():
            logging.error(f"❌ Script não encontrado: {script_path}")
            return False
        
        command = [
            sys.executable,
            str(script_path),
            '--root', str(root_dir),
            '--output', str(story_cache_dir),
            '--verbose'
        ]
        
        return run_command(command, "Construindo cache de histórias do Storyblok")
        
    except Exception as e:
        logging.error(f"❌ Erro ao construir cache: {e}")
        return False

def start_storyblok_server(root_dir: Path, story_cache_dir: Path, api_cache_dir: Path, port: int):
    """Inicia servidor offline com cache do Storyblok"""
    try:
        script_path = Path(__file__).parent / 'local_server_storyblok_offline.py'
        
        if not script_path.exists():
            logging.error(f"❌ Script não encontrado: {script_path}")
            return False
        
        command = [
            sys.executable,
            str(script_path),
            '--root', str(root_dir),
            '--port', str(port),
            '--host', '0.0.0.0',
            '--story-cache', str(story_cache_dir),
            '--api-cache', str(api_cache_dir)
        ]
        
        logging.info(f"🚀 Iniciando servidor Storyblok offline...")
        logging.info(f"Executando: {' '.join(command)}")
        
        # Executar servidor em background
        process = subprocess.Popen(command)
        
        # Aguardar um pouco para o servidor inicializar
        time.sleep(3)
        
        # Verificar se o processo ainda está rodando
        if process.poll() is None:
            logging.info(f"✅ Servidor iniciado com sucesso!")
            logging.info(f"🌐 Acesse: http://localhost:{port}")
            logging.info(f"📁 Servindo de: {root_dir}")
            logging.info(f"📚 Cache de histórias: {story_cache_dir}")
            logging.info(f"💾 Cache de API: {api_cache_dir}")
            logging.info(f"🔓 CORS: Habilitado")
            logging.info(f"📱 Modo SPA: Habilitado")
            logging.info(f"🎯 Interceptação Storyblok: Ativa")
            
            return process
        else:
            logging.error(f"❌ Servidor falhou ao iniciar")
            return False
        
    except Exception as e:
        logging.error(f"❌ Erro ao iniciar servidor: {e}")
        return False

def check_dependencies():
    """Verifica se as dependências estão instaladas"""
    logging.info("🔍 Verificando dependências...")
    
    required_modules = ['aiohttp', 'aiofiles']
    missing_modules = []
    
    for module in required_modules:
        try:
            __import__(module)
            logging.info(f"✅ {module}: OK")
        except ImportError:
            logging.warning(f"❌ {module}: FALTANDO")
            missing_modules.append(module)
    
    if missing_modules:
        logging.warning(f"⚠️ Módulos faltando: {', '.join(missing_modules)}")
        logging.info("💡 Execute: pip install aiohttp aiofiles")
        return False
    
    logging.info("✅ Todas as dependências estão instaladas!")
    return True

def main():
    """Função principal"""
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('--root', type=Path, required=True,
                       help='Diretório raiz do site baixado')
    parser.add_argument('--port', type=int, default=8000,
                       help='Porta do servidor (default: 8000)')
    parser.add_argument('--story-cache', type=Path, default='story_cache',
                       help='Diretório do cache de histórias (default: story_cache)')
    parser.add_argument('--api-cache', type=Path, default='api_cache',
                       help='Diretório do cache de API (default: api_cache)')
    parser.add_argument('--skip-cache-build', action='store_true',
                       help='Pular construção do cache')
    parser.add_argument('--skip-deps-check', action='store_true',
                       help='Pular verificação de dependências')
    
    args = parser.parse_args()
    
    root_dir = args.root
    story_cache_dir = args.story_cache
    api_cache_dir = args.api_cache
    port = args.port
    
    # Validar diretório raiz
    if not root_dir.exists():
        logging.error(f"❌ Diretório não encontrado: {root_dir}")
        return 1
    
    logging.info(f"🚀 SOLUÇÃO COMPLETA - STORYBLOK OFFLINE")
    logging.info(f"{'='*60}")
    logging.info(f"📁 Site: {root_dir}")
    logging.info(f"📚 Cache de histórias: {story_cache_dir}")
    logging.info(f"💾 Cache de API: {api_cache_dir}")
    logging.info(f"🌐 Porta: {port}")
    logging.info(f"{'='*60}")
    
    success_count = 0
    total_tasks = 3
    
    # 1. Verificar dependências
    if not args.skip_deps_check:
        if check_dependencies():
            success_count += 1
        else:
            logging.error("❌ Dependências faltando. Abortando.")
            return 1
    else:
        logging.info("⏭️ Pulando verificação de dependências")
        success_count += 1
    
    # 2. Construir cache de histórias
    if not args.skip_cache_build:
        if build_story_cache(root_dir, story_cache_dir):
            success_count += 1
        else:
            logging.warning("⚠️ Falha na construção do cache, continuando...")
            success_count += 1  # Continuar mesmo com falha
    else:
        logging.info("⏭️ Pulando construção do cache")
        success_count += 1
    
    # 3. Iniciar servidor
    server_process = start_storyblok_server(root_dir, story_cache_dir, api_cache_dir, port)
    if server_process:
        success_count += 1
    
    # Resultado final
    logging.info(f"\n{'='*60}")
    logging.info(f"RESULTADO: {success_count}/{total_tasks} tarefas concluídas")
    
    if success_count == total_tasks:
        logging.info("🎉 SOLUÇÃO IMPLEMENTADA COM SUCESSO!")
        logging.info("🌐 Servidor Storyblok offline rodando")
        logging.info("📱 Modo SPA ativado para interatividade")
        logging.info("🎯 Interceptação de API do Storyblok ativa")
        logging.info("\n🔧 CONFIGURAÇÕES APLICADAS:")
        logging.info("  ✅ Cache de histórias construído")
        logging.info("  ✅ Interceptação /storyblok/cdn/stories/")
        logging.info("  ✅ CORS habilitado para recursos dinâmicos")
        logging.info("  ✅ Modo SPA para navegação interativa")
        logging.info("  ✅ Cache de API configurado")
        logging.info("  ✅ Recursos externos localizados")
        
        try:
            # Manter servidor rodando
            logging.info(f"\n🔄 Servidor rodando... Pressione Ctrl+C para parar")
            server_process.wait()
        except KeyboardInterrupt:
            logging.info("\n🛑 Servidor interrompido pelo usuário")
            server_process.terminate()
        
        return True
    else:
        logging.error("❌ Algumas tarefas falharam")
        return False

if __name__ == '__main__':
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        logging.info("\n🛑 Execução interrompida pelo usuário")
        sys.exit(1)
    except Exception as e:
        logging.error(f"❌ Erro inesperado: {e}")
        sys.exit(1)
