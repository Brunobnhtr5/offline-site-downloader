#!/usr/bin/env python3
"""
cleanup_old_scripts.py - Remove scripts antigos que causam lentidão

Este script remove os scripts antigos que estão sendo usados como fallback
e causando lentidão no sistema. Mantém apenas os códigos novos (enhanced).

Usage:
    python cleanup_old_scripts.py [--dry-run] [--backup]
"""

import os
import shutil
import argparse
from pathlib import Path
from datetime import datetime

def main():
    parser = argparse.ArgumentParser(description="Remove old scripts that cause slowness")
    parser.add_argument('--dry-run', action='store_true',
                       help='Show what would be removed without actually removing')
    parser.add_argument('--backup', action='store_true',
                       help='Create backup before removing')
    
    args = parser.parse_args()
    
    script_dir = Path(__file__).parent
    
    # Scripts antigos que causam lentidão
    old_scripts = [
        'auto_download.py',  # Usa fallbacks para scripts antigos
        'safe_download.py',  # Versão simplificada mas menos eficiente
        'test_download.py',  # Apenas para testes
        'enhanced_orchestrator.py',  # Tem fallbacks para scripts antigos
        'super_robust_downloader.py',  # Também tem fallbacks
        'run_offline_download.py',  # Usa scripts antigos como fallback
        'downloader.py',  # CLI que pode usar scripts antigos
    ]
    
    # Scripts novos que devem ser mantidos
    new_scripts = [
        'enhanced_recover_site.py',
        'enhanced_retry_system.py', 
        'enhanced_url_normalizer.py',
        'enhanced_make_site_offline.py',
        'enhanced_build_story_cache.py',
        'local_server_offline.py',
        'fast_downloader.py',  # Novo script que usa apenas códigos novos
    ]
    
    print("="*80)
    print("🧹 LIMPEZA DE SCRIPTS ANTIGOS")
    print("="*80)
    print(f"📁 Diretório: {script_dir}")
    print(f"🕐 Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*80)
    
    if args.dry_run:
        print("🔍 MODO DRY-RUN - Nenhum arquivo será removido")
        print("="*80)
    
    # Verificar scripts existentes
    existing_old = []
    existing_new = []
    
    for script in old_scripts:
        script_path = script_dir / script
        if script_path.exists():
            existing_old.append(script)
            print(f"🗑️  Script antigo encontrado: {script}")
        else:
            print(f"ℹ️  Script antigo não encontrado: {script}")
    
    print("\n" + "-"*60)
    
    for script in new_scripts:
        script_path = script_dir / script
        if script_path.exists():
            existing_new.append(script)
            print(f"✅ Script novo encontrado: {script}")
        else:
            print(f"⚠️  Script novo não encontrado: {script}")
    
    print("\n" + "="*80)
    print("RESUMO:")
    print(f"Scripts antigos encontrados: {len(existing_old)}")
    print(f"Scripts novos encontrados: {len(existing_new)}")
    print("="*80)
    
    if not args.dry_run and existing_old:
        if args.backup:
            # Criar backup
            backup_dir = script_dir / f"backup_old_scripts_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            backup_dir.mkdir(exist_ok=True)
            print(f"📦 Criando backup em: {backup_dir}")
            
            for script in existing_old:
                script_path = script_dir / script
                backup_path = backup_dir / script
                shutil.copy2(script_path, backup_path)
                print(f"  📋 Backup: {script}")
        
        # Remover scripts antigos
        print("\n🗑️  Removendo scripts antigos...")
        for script in existing_old:
            script_path = script_dir / script
            try:
                script_path.unlink()
                print(f"  ✅ Removido: {script}")
            except Exception as e:
                print(f"  ❌ Erro ao remover {script}: {e}")
        
        print("\n✅ Limpeza concluída!")
        print("🚀 Agora use: python fast_downloader.py --url https://kprverse.com/")
    
    elif args.dry_run:
        print("\n🔍 Para executar a limpeza real, execute:")
        print("   python cleanup_old_scripts.py --backup")
        print("   python cleanup_old_scripts.py  # Sem backup")
    
    else:
        print("\n✅ Nenhum script antigo encontrado para remover!")

if __name__ == '__main__':
    main()
