#!/usr/bin/env python3
"""
analyze_and_cleanup.py - Analisa e limpa arquivos .py desnecessários

Este script analisa todos os arquivos .py na pasta e identifica quais funcionalidades
já foram implementadas no sistema final, permitindo remover arquivos obsoletos.

Usage:
    python analyze_and_cleanup.py [--dry-run] [--delete]
"""

import os
import sys
import json
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple
import argparse

class FileAnalyzer:
    """Analisa arquivos .py para identificar funcionalidades implementadas"""
    
    def __init__(self, workspace_dir: Path):
        self.workspace_dir = workspace_dir
        self.final_system_files = {
            'super_robust_downloader.py',
            'enhanced_recover_site.py',
            'enhanced_retry_system.py',
            'enhanced_url_normalizer.py',
            'enhanced_orchestrator.py',
            'enhanced_make_site_offline.py',
            'enhanced_build_story_cache.py',
            'auto_download.py',
            'local_server_offline.py'
        }
        
        # Funcionalidades implementadas no sistema final
        self.implemented_features = {
            'website_download': ['enhanced_recover_site.py', 'super_robust_downloader.py'],
            'retry_failed_urls': ['enhanced_retry_system.py', 'super_robust_downloader.py'],
            'url_normalization': ['enhanced_url_normalizer.py', 'super_robust_downloader.py'],
            'offline_processing': ['enhanced_make_site_offline.py', 'super_robust_downloader.py'],
            'story_extraction': ['enhanced_build_story_cache.py', 'super_robust_downloader.py'],
            'orchestration': ['enhanced_orchestrator.py', 'super_robust_downloader.py'],
            'auto_download': ['auto_download.py', 'super_robust_downloader.py'],
            'local_server': ['local_server_offline.py', 'super_robust_downloader.py'],
            'brotli_support': ['enhanced_retry_system.py', 'enhanced_recover_site.py'],
            'checkpointing': ['super_robust_downloader.py', 'enhanced_orchestrator.py'],
            'progress_monitoring': ['super_robust_downloader.py', 'auto_download.py']
        }
        
        # Arquivos que podem ser removidos (funcionalidades implementadas)
        self.obsolete_files = []
        
        # Arquivos que devem ser mantidos (funcionalidades únicas)
        self.keep_files = []
        
        # Arquivos de utilidade que devem ser mantidos
        self.utility_files = {
            'clean_download_directory.py',
            'test_download.py',
            'safe_download.py',
            'run_offline_download.py'
        }
    
    def analyze_file(self, file_path: Path) -> Dict:
        """Analisa um arquivo .py para identificar suas funcionalidades"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            return {'error': str(e)}
        
        # Identifica funcionalidades baseado no conteúdo
        features = []
        
        # Padrões de funcionalidades
        patterns = {
            'website_download': [
                r'def.*recover.*site|def.*download.*site|def.*crawl',
                r'playwright|aiohttp.*download|goto.*url',
                r'enhanced_recover_site|recover_site'
            ],
            'retry_failed_urls': [
                r'def.*retry|def.*recover.*failed|retry.*failed',
                r'retry_failed_downloads|retry_quickfix|recover_failed'
            ],
            'url_normalization': [
                r'def.*normalize|escape.*sequence|clean.*url',
                r'\\u002F|\\/|host.*embed'
            ],
            'offline_processing': [
                r'def.*make.*offline|def.*process.*offline',
                r'make_site_offline|offline.*processing'
            ],
            'story_extraction': [
                r'def.*extract.*story|def.*build.*cache|window\.__NUXT__',
                r'build_story_cache|story.*extraction'
            ],
            'blob_capture': [
                r'def.*capture.*blob|blob.*url|blob:',
                r'capture_blobs'
            ],
            'large_file_download': [
                r'def.*download.*large|webm|mp4.*download',
                r'download_large_webms|large.*file'
            ],
            'selenium_fallback': [
                r'selenium|webdriver|chrome.*options',
                r'recover_with_selenium'
            ],
            'brotli_support': [
                r'brotli|decompress.*br|content.*encoding.*br'
            ],
            'proxy_server': [
                r'def.*proxy|proxy.*server|proxy.*endpoint',
                r'local_proxy_server|patch_proxy_endpoint'
            ],
            'gui_interface': [
                r'tkinter|gui|interface|window.*create',
                r'offline_downloader_gui'
            ],
            'file_reorganization': [
                r'def.*reorganize|reorganize.*files',
                r'reorganize_files'
            ]
        }
        
        for feature, pattern_list in patterns.items():
            for pattern in pattern_list:
                if re.search(pattern, content, re.IGNORECASE):
                    features.append(feature)
                    break
        
        return {
            'file': file_path.name,
            'features': list(set(features)),
            'size': file_path.stat().st_size,
            'lines': len(content.splitlines())
        }
    
    def analyze_all_files(self) -> Dict:
        """Analisa todos os arquivos .py na pasta"""
        results = {}
        all_py_files = list(self.workspace_dir.glob('*.py'))
        
        print(f"Analisando {len(all_py_files)} arquivos .py...")
        
        for file_path in all_py_files:
            if file_path.name in self.final_system_files:
                continue  # Pular arquivos do sistema final
            
            analysis = self.analyze_file(file_path)
            if 'error' not in analysis:
                results[file_path.name] = analysis
        
        return results
    
    def categorize_files(self, analysis_results: Dict) -> Tuple[List[str], List[str], List[str]]:
        """Categoriza arquivos em obsoletos, únicos e utilitários"""
        obsolete = []
        unique = []
        utilities = []
        
        for filename, analysis in analysis_results.items():
            if filename in self.utility_files:
                utilities.append(filename)
                continue
            
            features = analysis['features']
            
            # Verifica se todas as funcionalidades estão implementadas no sistema final
            all_implemented = True
            for feature in features:
                if feature not in self.implemented_features:
                    all_implemented = False
                    break
                # Verifica se pelo menos um arquivo do sistema final implementa esta funcionalidade
                feature_implemented = False
                for final_file in self.final_system_files:
                    if final_file in self.implemented_features[feature]:
                        feature_implemented = True
                        break
                if not feature_implemented:
                    all_implemented = False
                    break
            
            if all_implemented and features:
                obsolete.append(filename)
            else:
                unique.append(filename)
        
        return obsolete, unique, utilities
    
    def generate_report(self, analysis_results: Dict, obsolete: List[str], unique: List[str], utilities: List[str]) -> str:
        """Gera relatório de análise"""
        report = []
        report.append("="*80)
        report.append("RELATÓRIO DE ANÁLISE DE ARQUIVOS .PY")
        report.append("="*80)
        report.append(f"Total de arquivos analisados: {len(analysis_results)}")
        report.append(f"Arquivos obsoletos (podem ser removidos): {len(obsolete)}")
        report.append(f"Arquivos únicos (manter): {len(unique)}")
        report.append(f"Arquivos utilitários (manter): {len(utilities)}")
        report.append("")
        
        if obsolete:
            report.append("ARQUIVOS OBSOLETOS (funcionalidades implementadas no sistema final):")
            report.append("-" * 60)
            for filename in sorted(obsolete):
                analysis = analysis_results[filename]
                report.append(f"  ❌ {filename}")
                report.append(f"     Funcionalidades: {', '.join(analysis['features']) if analysis['features'] else 'Nenhuma identificada'}")
                report.append(f"     Tamanho: {analysis['size']} bytes, Linhas: {analysis['lines']}")
                report.append("")
        
        if unique:
            report.append("ARQUIVOS ÚNICOS (manter - funcionalidades não implementadas):")
            report.append("-" * 60)
            for filename in sorted(unique):
                analysis = analysis_results[filename]
                report.append(f"  ✅ {filename}")
                report.append(f"     Funcionalidades: {', '.join(analysis['features']) if analysis['features'] else 'Nenhuma identificada'}")
                report.append(f"     Tamanho: {analysis['size']} bytes, Linhas: {analysis['lines']}")
                report.append("")
        
        if utilities:
            report.append("ARQUIVOS UTILITÁRIOS (manter):")
            report.append("-" * 60)
            for filename in sorted(utilities):
                analysis = analysis_results[filename]
                report.append(f"  🔧 {filename}")
                report.append(f"     Funcionalidades: {', '.join(analysis['features']) if analysis['features'] else 'Nenhuma identificada'}")
                report.append(f"     Tamanho: {analysis['size']} bytes, Linhas: {analysis['lines']}")
                report.append("")
        
        report.append("SISTEMA FINAL (arquivos principais):")
        report.append("-" * 60)
        for filename in sorted(self.final_system_files):
            report.append(f"  🚀 {filename}")
        report.append("")
        
        return "\n".join(report)
    
    def delete_obsolete_files(self, obsolete_files: List[str], dry_run: bool = True) -> List[str]:
        """Remove arquivos obsoletos"""
        deleted = []
        
        for filename in obsolete_files:
            file_path = self.workspace_dir / filename
            if file_path.exists():
                if dry_run:
                    print(f"[DRY RUN] Seria removido: {filename}")
                else:
                    try:
                        file_path.unlink()
                        print(f"✅ Removido: {filename}")
                        deleted.append(filename)
                    except Exception as e:
                        print(f"❌ Erro ao remover {filename}: {e}")
            else:
                print(f"⚠️ Arquivo não encontrado: {filename}")
        
        return deleted

def main():
    parser = argparse.ArgumentParser(description="Analisa e limpa arquivos .py desnecessários")
    parser.add_argument("--dry-run", action="store_true", help="Apenas simula, não remove arquivos")
    parser.add_argument("--delete", action="store_true", help="Remove arquivos obsoletos")
    parser.add_argument("--report", help="Salva relatório em arquivo")
    
    args = parser.parse_args()
    
    workspace_dir = Path(__file__).parent
    analyzer = FileAnalyzer(workspace_dir)
    
    print("🔍 Analisando arquivos .py...")
    analysis_results = analyzer.analyze_all_files()
    
    print("📊 Categorizando arquivos...")
    obsolete, unique, utilities = analyzer.categorize_files(analysis_results)
    
    print("📝 Gerando relatório...")
    report = analyzer.generate_report(analysis_results, obsolete, unique, utilities)
    
    print(report)
    
    if args.report:
        with open(args.report, 'w', encoding='utf-8') as f:
            f.write(report)
        print(f"\n📄 Relatório salvo em: {args.report}")
    
    if args.delete and obsolete:
        print(f"\n🗑️ Removendo {len(obsolete)} arquivos obsoletos...")
        deleted = analyzer.delete_obsolete_files(obsolete, dry_run=False)
        print(f"✅ {len(deleted)} arquivos removidos com sucesso")
    elif obsolete:
        print(f"\n💡 Use --delete para remover {len(obsolete)} arquivos obsoletos")
        print("💡 Use --dry-run para simular a remoção")

if __name__ == "__main__":
    main()
