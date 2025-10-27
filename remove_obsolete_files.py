#!/usr/bin/env python3
"""
remove_obsolete_files.py - Remove arquivos .py obsoletos

Remove arquivos cujas funcionalidades foram implementadas no sistema final.

Usage:
    python remove_obsolete_files.py [--dry-run]
"""

import os
import sys
from pathlib import Path
import argparse

def main():
    parser = argparse.ArgumentParser(description="Remove arquivos .py obsoletos")
    parser.add_argument("--dry-run", action="store_true", help="Apenas simula, não remove arquivos")
    args = parser.parse_args()
    
    workspace_dir = Path(__file__).parent
    
    # Lista de arquivos obsoletos (funcionalidades implementadas no sistema final)
    obsolete_files = [
        'build_story_cache.py',           # → enhanced_build_story_cache.py
        'capture_blobs.py',               # → enhanced_recover_site.py (capture_iframes)
        'download_and_setup_site.py',     # → enhanced_orchestrator.py + super_robust_downloader.py
        'download_large_webms.py',        # → enhanced_retry_system.py (VideoRetryStrategy)
        'extract_failed_urls.py',         # → enhanced_recover_site.py (logging + checkpointing)
        'make_site_offline.py',           # → enhanced_make_site_offline.py
        'process_failed_urls.py',         # → enhanced_retry_system.py
        'recover_failed_with_brotli.py',  # → enhanced_retry_system.py (Brotli decompression)
        'recover_failed.py',              # → enhanced_retry_system.py
        'recover_site.py',                # → enhanced_recover_site.py + super_robust_downloader.py
        'recover_with_selenium.py',       # → enhanced_retry_system.py (CDNRetryStrategy)
        'reorganize_files.py',            # → enhanced_make_site_offline.py (organize_by_type)
        'retry_failed_downloads.py',      # → enhanced_retry_system.py
        'retry_large_webms.py',           # → enhanced_retry_system.py (VideoRetryStrategy)
        'retry_quickfix.py'               # → enhanced_url_normalizer.py + enhanced_retry_system.py
    ]
    
    print("="*80)
    print("REMOVENDO ARQUIVOS OBSOLETOS")
    print("="*80)
    print(f"Modo: {'SIMULAÇÃO' if args.dry_run else 'REAL'}")
    print(f"Arquivos a serem removidos: {len(obsolete_files)}")
    print("="*80)
    
    removed_count = 0
    error_count = 0
    
    for filename in obsolete_files:
        file_path = workspace_dir / filename
        
        if not file_path.exists():
            print(f"⚠️  Arquivo não encontrado: {filename}")
            continue
        
        try:
            if args.dry_run:
                print(f"[DRY RUN] Seria removido: {filename}")
            else:
                file_path.unlink()
                print(f"✅ Removido: {filename}")
                removed_count += 1
        except Exception as e:
            print(f"❌ Erro ao remover {filename}: {e}")
            error_count += 1
    
    print("="*80)
    if args.dry_run:
        print(f"SIMULAÇÃO CONCLUÍDA")
        print(f"Arquivos que seriam removidos: {len(obsolete_files)}")
        print("Use sem --dry-run para remover os arquivos")
    else:
        print(f"REMOÇÃO CONCLUÍDA")
        print(f"Arquivos removidos: {removed_count}")
        print(f"Erros: {error_count}")
    print("="*80)

if __name__ == "__main__":
    main()
