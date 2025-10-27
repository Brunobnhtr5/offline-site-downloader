#!/usr/bin/env python3
"""
clean_download_directory.py - Script para limpar e corrigir problemas no diretório de download

Este script resolve problemas comuns como:
- Conflitos entre arquivos e diretórios (WinError 183)
- Problemas de permissão
- Estrutura de diretórios corrompida
- Arquivos órfãos

Usage:
    python clean_download_directory.py [--dir DIR] [--force]
"""

import os
import shutil
import argparse
import logging
from pathlib import Path
from typing import List, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class DirectoryCleaner:
    """Limpa e corrige problemas no diretório de download"""
    
    def __init__(self, target_dir: Path, force: bool = False):
        self.target_dir = Path(target_dir)
        self.force = force
        self.logger = logging.getLogger(__name__)
        self.conflicts_found = []
        self.files_removed = []
        self.dirs_removed = []
        
    def clean(self) -> bool:
        """Executa a limpeza completa do diretório"""
        self.logger.info(f"Iniciando limpeza do diretório: {self.target_dir}")
        
        if not self.target_dir.exists():
            self.logger.warning(f"Diretório não existe: {self.target_dir}")
            return False
        
        try:
            # 1. Identificar conflitos arquivo/diretório
            self._identify_conflicts()
            
            # 2. Resolver conflitos
            self._resolve_conflicts()
            
            # 3. Limpar arquivos temporários
            self._clean_temp_files()
            
            # 4. Verificar permissões
            self._fix_permissions()
            
            # 5. Reorganizar estrutura se necessário
            self._reorganize_structure()
            
            self.logger.info("Limpeza concluída com sucesso!")
            self._print_summary()
            return True
            
        except Exception as e:
            self.logger.error(f"Erro durante limpeza: {e}")
            return False
    
    def _identify_conflicts(self):
        """Identifica conflitos entre arquivos e diretórios"""
        self.logger.info("Identificando conflitos...")
        
        for root, dirs, files in os.walk(self.target_dir):
            root_path = Path(root)
            
            # Verificar se há arquivo e diretório com mesmo nome
            for item in os.listdir(root_path):
                item_path = root_path / item
                
                # Se é um diretório, verificar se existe arquivo com mesmo nome
                if item_path.is_dir():
                    potential_file = item_path.with_suffix('.html')
                    if potential_file.exists() and potential_file.is_file():
                        self.conflicts_found.append({
                            'type': 'dir_file_conflict',
                            'directory': str(item_path),
                            'file': str(potential_file),
                            'action': 'merge_file_into_dir'
                        })
                
                # Se é um arquivo, verificar se existe diretório com mesmo nome (sem extensão)
                elif item_path.is_file():
                    name_without_ext = item_path.stem
                    potential_dir = item_path.parent / name_without_ext
                    if potential_dir.exists() and potential_dir.is_dir():
                        self.conflicts_found.append({
                            'type': 'file_dir_conflict',
                            'file': str(item_path),
                            'directory': str(potential_dir),
                            'action': 'move_file_into_dir'
                        })
        
        self.logger.info(f"Encontrados {len(self.conflicts_found)} conflitos")
    
    def _resolve_conflicts(self):
        """Resolve conflitos identificados"""
        self.logger.info("Resolvendo conflitos...")
        
        for conflict in self.conflicts_found:
            try:
                if conflict['type'] == 'dir_file_conflict':
                    self._resolve_dir_file_conflict(conflict)
                elif conflict['type'] == 'file_dir_conflict':
                    self._resolve_file_dir_conflict(conflict)
            except Exception as e:
                self.logger.error(f"Erro ao resolver conflito {conflict}: {e}")
    
    def _resolve_dir_file_conflict(self, conflict):
        """Resolve conflito onde existe diretório e arquivo com nomes similares"""
        dir_path = Path(conflict['directory'])
        file_path = Path(conflict['file'])
        
        # Mover arquivo para dentro do diretório
        new_file_path = dir_path / 'index.html'
        
        if not new_file_path.exists():
            shutil.move(str(file_path), str(new_file_path))
            self.files_removed.append(str(file_path))
            self.logger.info(f"Movido {file_path} -> {new_file_path}")
        else:
            # Se já existe index.html, renomear o arquivo
            counter = 1
            while new_file_path.exists():
                new_file_path = dir_path / f'index_{counter}.html'
                counter += 1
            
            shutil.move(str(file_path), str(new_file_path))
            self.files_removed.append(str(file_path))
            self.logger.info(f"Movido {file_path} -> {new_file_path}")
    
    def _resolve_file_dir_conflict(self, conflict):
        """Resolve conflito onde existe arquivo e diretório com nomes similares"""
        file_path = Path(conflict['file'])
        dir_path = Path(conflict['directory'])
        
        # Mover arquivo para dentro do diretório
        new_file_path = dir_path / file_path.name
        
        if not new_file_path.exists():
            shutil.move(str(file_path), str(new_file_path))
            self.files_removed.append(str(file_path))
            self.logger.info(f"Movido {file_path} -> {new_file_path}")
        else:
            # Se já existe arquivo com mesmo nome, renomear
            counter = 1
            stem = file_path.stem
            ext = file_path.suffix
            while new_file_path.exists():
                new_file_path = dir_path / f'{stem}_{counter}{ext}'
                counter += 1
            
            shutil.move(str(file_path), str(new_file_path))
            self.files_removed.append(str(file_path))
            self.logger.info(f"Movido {file_path} -> {new_file_path}")
    
    def _clean_temp_files(self):
        """Remove arquivos temporários e desnecessários"""
        self.logger.info("Limpando arquivos temporários...")
        
        temp_patterns = [
            '*.tmp', '*.temp', '*.log', '*.cache',
            'Thumbs.db', '.DS_Store', 'desktop.ini'
        ]
        
        for root, dirs, files in os.walk(self.target_dir):
            for file in files:
                file_path = Path(root) / file
                
                # Verificar se é arquivo temporário
                if any(file.lower().endswith(pattern.replace('*', '')) for pattern in temp_patterns):
                    try:
                        file_path.unlink()
                        self.files_removed.append(str(file_path))
                        self.logger.info(f"Removido arquivo temporário: {file_path}")
                    except Exception as e:
                        self.logger.warning(f"Não foi possível remover {file_path}: {e}")
    
    def _fix_permissions(self):
        """Corrige problemas de permissão"""
        self.logger.info("Corrigindo permissões...")
        
        try:
            # Tornar diretório gravável
            os.chmod(self.target_dir, 0o755)
            
            # Tornar todos os arquivos graváveis
            for root, dirs, files in os.walk(self.target_dir):
                for file in files:
                    file_path = Path(root) / file
                    try:
                        os.chmod(file_path, 0o644)
                    except Exception as e:
                        self.logger.warning(f"Não foi possível alterar permissão de {file_path}: {e}")
                
                for dir_name in dirs:
                    dir_path = Path(root) / dir_name
                    try:
                        os.chmod(dir_path, 0o755)
                    except Exception as e:
                        self.logger.warning(f"Não foi possível alterar permissão de {dir_path}: {e}")
                        
        except Exception as e:
            self.logger.warning(f"Erro ao corrigir permissões: {e}")
    
    def _reorganize_structure(self):
        """Reorganiza a estrutura de diretórios se necessário"""
        self.logger.info("Verificando estrutura de diretórios...")
        
        # Verificar se existe index.html na raiz
        index_file = self.target_dir / 'index.html'
        if not index_file.exists():
            self.logger.warning("index.html não encontrado na raiz. Procurando alternativas...")
            
            # Procurar por arquivos HTML na raiz
            html_files = list(self.target_dir.glob('*.html'))
            if html_files:
                # Renomear o primeiro arquivo HTML encontrado para index.html
                first_html = html_files[0]
                shutil.move(str(first_html), str(index_file))
                self.logger.info(f"Renomeado {first_html} -> {index_file}")
    
    def _print_summary(self):
        """Imprime resumo da limpeza"""
        print("\n" + "="*60)
        print("RESUMO DA LIMPEZA")
        print("="*60)
        print(f"Conflitos encontrados: {len(self.conflicts_found)}")
        print(f"Arquivos removidos: {len(self.files_removed)}")
        print(f"Diretórios removidos: {len(self.dirs_removed)}")
        
        if self.conflicts_found:
            print("\nConflitos resolvidos:")
            for conflict in self.conflicts_found:
                print(f"  - {conflict['type']}: {conflict.get('action', 'N/A')}")
        
        if self.files_removed:
            print(f"\nArquivos removidos: {len(self.files_removed)}")
        
        print("="*60)

def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('--dir', type=Path, default='downloaded_site',
                       help='Diretório para limpar (default: downloaded_site)')
    parser.add_argument('--force', action='store_true',
                       help='Forçar limpeza sem confirmação')
    
    args = parser.parse_args()
    
    # Confirmar se não for modo force
    if not args.force:
        response = input(f"Tem certeza que deseja limpar o diretório {args.dir}? (y/N): ")
        if response.lower() != 'y':
            print("Operação cancelada.")
            return
    
    # Executar limpeza
    cleaner = DirectoryCleaner(args.dir, args.force)
    success = cleaner.clean()
    
    if success:
        print("Limpeza concluída com sucesso!")
    else:
        print("Erro durante a limpeza. Verifique os logs.")
        exit(1)

if __name__ == '__main__':
    main()
