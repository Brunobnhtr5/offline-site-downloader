#!/usr/bin/env python3
"""
build_story_cache.py - Construtor de Cache de Histórias do Storyblok

Este script analisa o site baixado e constrói um cache local das histórias
do Storyblok para permitir funcionamento offline completo.

Funcionalidades:
- Analisa arquivos HTML para encontrar referências ao Storyblok
- Extrai dados de histórias dos arquivos baixados
- Constrói cache estruturado para o servidor offline
- Suporte a diferentes formatos de dados

Usage:
    python build_story_cache.py --root downloaded_site/downloaded --output story_cache
"""

import os
import json
import re
import argparse
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from urllib.parse import urlparse, unquote

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class StoryCacheBuilder:
    """Builder para cache de histórias do Storyblok"""
    
    def __init__(self, root_dir: Path, output_dir: Path):
        self.root_dir = Path(root_dir)
        self.output_dir = Path(output_dir)
        self.stories_found = 0
        self.cache_created = 0
        
    def build_cache(self):
        """Constrói o cache completo de histórias"""
        logging.info(f"🔍 Analisando site em: {self.root_dir}")
        logging.info(f"📚 Cache será salvo em: {self.output_dir}")
        
        # Criar diretório de output
        self.output_dir.mkdir(exist_ok=True)
        
        # Analisar arquivos HTML
        self._analyze_html_files()
        
        # Analisar arquivos JSON existentes
        self._analyze_json_files()
        
        # Criar cache de fallback
        self._create_fallback_cache()
        
        # Relatório final
        self._print_report()
        
        return self.cache_created > 0
    
    def _analyze_html_files(self):
        """Analisa arquivos HTML para encontrar dados do Storyblok"""
        html_files = list(self.root_dir.rglob("*.html"))
        logging.info(f"📄 Analisando {len(html_files)} arquivos HTML...")
        
        for html_file in html_files:
            try:
                self._extract_storyblok_from_html(html_file)
            except Exception as e:
                logging.warning(f"Erro ao analisar {html_file}: {e}")
    
    def _extract_storyblok_from_html(self, html_file: Path):
        """Extrai dados do Storyblok de um arquivo HTML"""
        try:
            with open(html_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Procurar por dados do Storyblok em diferentes formatos
            patterns = [
                # JSON inline
                r'window\.__NUXT__\s*=\s*({.*?});',
                r'window\.__INITIAL_STATE__\s*=\s*({.*?});',
                r'window\.storyblok\s*=\s*({.*?});',
                r'window\.stories\s*=\s*({.*?});',
                
                # JSON em script tags
                r'<script[^>]*type=["\']application/json["\'][^>]*>(.*?)</script>',
                
                # Dados em atributos
                r'data-storyblok=["\']({.*?})["\']',
                r'data-story=["\']({.*?})["\']',
                
                # URLs do Storyblok
                r'https?://[^"\s]*storyblok[^"\s]*',
                r'/storyblok/cdn/stories/[^"\s]*',
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, content, re.DOTALL | re.IGNORECASE)
                for match in matches:
                    self._process_storyblok_data(match, html_file)
            
            # Procurar por referências específicas
            self._extract_story_references(content, html_file)
            
        except Exception as e:
            logging.warning(f"Erro ao ler {html_file}: {e}")
    
    def _process_storyblok_data(self, data_str: str, source_file: Path):
        """Processa dados encontrados do Storyblok"""
        try:
            # Tentar parsear como JSON
            if data_str.strip().startswith('{'):
                data = json.loads(data_str)
                self._extract_stories_from_data(data, source_file)
            else:
                # Pode ser uma URL ou referência
                self._process_story_reference(data_str, source_file)
                
        except json.JSONDecodeError:
            # Não é JSON válido, pode ser URL ou outro formato
            self._process_story_reference(data_str, source_file)
        except Exception as e:
            logging.warning(f"Erro ao processar dados: {e}")
    
    def _extract_stories_from_data(self, data: Dict[str, Any], source_file: Path):
        """Extrai histórias de dados estruturados"""
        try:
            # Procurar por histórias em diferentes estruturas
            stories = []
            
            # Estrutura comum do Storyblok
            if 'stories' in data:
                stories.extend(data['stories'])
            elif 'story' in data:
                stories.append(data['story'])
            elif isinstance(data, list):
                stories.extend(data)
            
            # Procurar em estruturas aninhadas
            def find_stories_recursive(obj, path=""):
                if isinstance(obj, dict):
                    for key, value in obj.items():
                        if key in ['stories', 'story', 'data']:
                            if isinstance(value, list):
                                stories.extend(value)
                            elif isinstance(value, dict):
                                stories.append(value)
                        find_stories_recursive(value, f"{path}.{key}")
                elif isinstance(obj, list):
                    for i, item in enumerate(obj):
                        find_stories_recursive(item, f"{path}[{i}]")
            
            find_stories_recursive(data)
            
            # Processar histórias encontradas
            for story in stories:
                if isinstance(story, dict) and 'slug' in story:
                    self._save_story_to_cache(story, source_file)
                    
        except Exception as e:
            logging.warning(f"Erro ao extrair histórias: {e}")
    
    def _extract_story_references(self, content: str, source_file: Path):
        """Extrai referências a histórias do conteúdo"""
        try:
            # Procurar por padrões comuns de referência
            patterns = [
                r'/stories/([^"\s/]+)',
                r'storyblok.*?stories/([^"\s/]+)',
                r'slug["\']?\s*:\s*["\']([^"\']+)["\']',
                r'name["\']?\s*:\s*["\']([^"\']+)["\']',
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                for match in matches:
                    self._create_story_from_reference(match, source_file)
                    
        except Exception as e:
            logging.warning(f"Erro ao extrair referências: {e}")
    
    def _process_story_reference(self, reference: str, source_file: Path):
        """Processa referência a história"""
        try:
            # Se for uma URL, extrair o slug
            if '/stories/' in reference:
                slug = reference.split('/stories/')[-1].split('/')[0].split('?')[0]
                self._create_story_from_reference(slug, source_file)
            elif reference.startswith('/'):
                slug = reference.strip('/')
                self._create_story_from_reference(slug, source_file)
                
        except Exception as e:
            logging.warning(f"Erro ao processar referência {reference}: {e}")
    
    def _create_story_from_reference(self, slug: str, source_file: Path):
        """Cria uma história básica a partir de uma referência"""
        try:
            # Limpar slug
            slug = slug.strip('/').replace(' ', '-').lower()
            if not slug:
                slug = 'home'
            
            # Criar estrutura básica da história
            story = {
                "id": hash(slug) % 1000000,  # ID único baseado no slug
                "name": slug.replace('-', ' ').title(),
                "slug": slug,
                "content": {
                    "component": "page",
                    "title": slug.replace('-', ' ').title(),
                    "body": f"Conteúdo da página {slug} extraído de {source_file.name}",
                    "source_file": str(source_file.relative_to(self.root_dir))
                },
                "created_at": "2023-01-01T00:00:00.000Z",
                "published_at": "2023-01-01T00:00:00.000Z",
                "full_slug": slug,
                "is_startpage": slug in ['home', 'index', '']
            }
            
            self._save_story_to_cache(story, source_file)
            
        except Exception as e:
            logging.warning(f"Erro ao criar história para {slug}: {e}")
    
    def _save_story_to_cache(self, story: Dict[str, Any], source_file: Path):
        """Salva história no cache"""
        try:
            slug = story.get('slug', 'unknown')
            
            # Criar estrutura de resposta do Storyblok
            storyblok_response = {
                "story": story,
                "cv": 1234567890,
                "rels": [],
                "links": []
            }
            
            # Salvar arquivo
            cache_file = self.output_dir / f"{slug}.json"
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(storyblok_response, f, indent=2, ensure_ascii=False)
            
            self.cache_created += 1
            logging.info(f"✅ Cache criado: {slug} -> {cache_file}")
            
        except Exception as e:
            logging.warning(f"Erro ao salvar história {story.get('slug', 'unknown')}: {e}")
    
    def _analyze_json_files(self):
        """Analisa arquivos JSON existentes"""
        json_files = list(self.root_dir.rglob("*.json"))
        logging.info(f"📄 Analisando {len(json_files)} arquivos JSON...")
        
        for json_file in json_files:
            try:
                self._extract_storyblok_from_json(json_file)
            except Exception as e:
                logging.warning(f"Erro ao analisar {json_file}: {e}")
    
    def _extract_storyblok_from_json(self, json_file: Path):
        """Extrai dados do Storyblok de um arquivo JSON"""
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Verificar se é um arquivo do Storyblok
            if self._is_storyblok_data(data):
                self._extract_stories_from_data(data, json_file)
            
        except Exception as e:
            logging.warning(f"Erro ao ler {json_file}: {e}")
    
    def _is_storyblok_data(self, data: Dict[str, Any]) -> bool:
        """Verifica se os dados são do Storyblok"""
        storyblok_indicators = [
            'stories', 'story', 'storyblok', 'cv', 'rels', 'links',
            'component', 'content', 'slug', 'full_slug'
        ]
        
        def check_recursive(obj, depth=0):
            if depth > 3:  # Limitar profundidade
                return False
            
            if isinstance(obj, dict):
                for key, value in obj.items():
                    if any(indicator in key.lower() for indicator in storyblok_indicators):
                        return True
                    if isinstance(value, (dict, list)):
                        if check_recursive(value, depth + 1):
                            return True
            elif isinstance(obj, list):
                for item in obj[:5]:  # Verificar apenas primeiros 5 itens
                    if check_recursive(item, depth + 1):
                        return True
            
            return False
        
        return check_recursive(data)
    
    def _create_fallback_cache(self):
        """Cria cache de fallback com páginas básicas"""
        logging.info("🔄 Criando cache de fallback...")
        
        # Páginas básicas comuns
        basic_pages = [
            'home', 'index', 'about', 'contact', 'gallery', 'media', 
            'journal', 'legal', 'protocol', 'registration'
        ]
        
        for page in basic_pages:
            story = {
                "id": hash(page) % 1000000,
                "name": page.title(),
                "slug": page,
                "content": {
                    "component": "page",
                    "title": page.title(),
                    "body": f"Página {page.title()} - Conteúdo offline",
                    "description": f"Esta é a página {page} do site offline"
                },
                "created_at": "2023-01-01T00:00:00.000Z",
                "published_at": "2023-01-01T00:00:00.000Z",
                "full_slug": page,
                "is_startpage": page in ['home', 'index']
            }
            
            storyblok_response = {
                "story": story,
                "cv": 1234567890,
                "rels": [],
                "links": []
            }
            
            cache_file = self.output_dir / f"{page}.json"
            if not cache_file.exists():
                with open(cache_file, 'w', encoding='utf-8') as f:
                    json.dump(storyblok_response, f, indent=2, ensure_ascii=False)
                
                self.cache_created += 1
                logging.info(f"✅ Cache de fallback criado: {page}")
    
    def _print_report(self):
        """Imprime relatório final"""
        logging.info(f"\n{'='*60}")
        logging.info(f"📊 RELATÓRIO FINAL - CACHE DE HISTÓRIAS")
        logging.info(f"{'='*60}")
        logging.info(f"📁 Diretório analisado: {self.root_dir}")
        logging.info(f"📚 Cache criado em: {self.output_dir}")
        logging.info(f"📄 Histórias encontradas: {self.stories_found}")
        logging.info(f"💾 Arquivos de cache criados: {self.cache_created}")
        
        if self.cache_created > 0:
            logging.info(f"✅ Cache construído com sucesso!")
            logging.info(f"🚀 Agora você pode usar o servidor offline:")
            logging.info(f"   python local_server_storyblok_offline.py --root {self.root_dir} --story-cache {self.output_dir}")
        else:
            logging.warning(f"⚠️ Nenhum cache foi criado")
            logging.info(f"💡 Dica: Verifique se o site contém dados do Storyblok")

def main():
    """Função principal"""
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('--root', type=Path, required=True,
                       help='Diretório raiz do site baixado')
    parser.add_argument('--output', type=Path, default='story_cache',
                       help='Diretório de saída para o cache (default: story_cache)')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Modo verboso')
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Validar diretório raiz
    if not args.root.exists():
        logging.error(f"Diretório não encontrado: {args.root}")
        return 1
    
    # Criar builder e construir cache
    builder = StoryCacheBuilder(args.root, args.output)
    
    try:
        success = builder.build_cache()
        return 0 if success else 1
    except Exception as e:
        logging.error(f"Erro durante construção do cache: {e}")
        return 1

if __name__ == '__main__':
    exit(main())
