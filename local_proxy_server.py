#!/usr/bin/env python3
"""
local_proxy_server.py - Servidor proxy local para sites offline

Este servidor intercepta requisições para APIs e CDNs externos, servindo conteúdo
do cache local quando possível.
"""

import os
import json
from typing import Dict, Optional
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import logging

class OfflineProxyHandler(SimpleHTTPRequestHandler):
    """Handler personalizado para servir conteúdo offline"""
    
    def __init__(self, *args, cache_dir: str = 'story_cache', **kwargs):
        self.cache_dir = cache_dir
        self.story_index: Optional[Dict] = None
        self.load_story_index()
        super().__init__(*args, **kwargs)
        
    def load_story_index(self):
        """Carrega o índice de histórias do cache"""
        index_path = os.path.join(self.cache_dir, 'index.json')
        if os.path.exists(index_path):
            try:
                with open(index_path, 'r', encoding='utf-8') as f:
                    self.story_index = json.load(f)
            except Exception as e:
                logging.error(f"Erro ao carregar índice de histórias: {e}")
                self.story_index = None
                
    def do_GET(self):
        """Processa requisições GET"""
        parsed = urlparse(self.path)
        
        # Se for uma requisição para a API do Storyblok
        if parsed.path.startswith('/api/stories'):
            # Extrai slug da query
            params = parse_qs(parsed.query)
            slug = params.get('slug', [''])[0]
            
            if slug and self.story_index:
                # Procura história no cache
                story_info = self.story_index['stories'].get(slug)
                if story_info:
                    story_file = os.path.join(self.cache_dir, story_info['file'])
                    if os.path.exists(story_file):
                        try:
                            with open(story_file, 'r', encoding='utf-8') as f:
                                story_data = json.load(f)
                                
                            # Retorna história do cache
                            self.send_response(200)
                            self.send_header('Content-Type', 'application/json')
                            self.end_headers()
                            self.wfile.write(json.dumps({
                                'story': story_data,
                                'cv': story_info.get('updated_at', 0)
                            }).encode())
                            return
                        except Exception as e:
                            logging.error(f"Erro ao servir história {slug}: {e}")
            
            # Se não encontrou no cache, retorna 404
            self.send_error(404, f"História não encontrada: {slug}")
            return
            
        # Para outros arquivos, tenta servir do diretório base
        return super().do_GET()

def run_server(port: int = 8000, directory: str = '.', cache_dir: str = 'story_cache'):
    """Inicia o servidor proxy local"""
    
    # Configura o diretório base
    os.chdir(directory)
    
    # Cria handler com o diretório de cache
    handler = lambda *args, **kwargs: OfflineProxyHandler(*args, 
                                                        cache_dir=cache_dir, 
                                                        directory=directory,
                                                        **kwargs)
    
    # Inicia o servidor
    server = HTTPServer(('localhost', port), handler)
    print(f"Servidor iniciado em http://localhost:{port}")
    print(f"Servindo arquivos de: {directory}")
    print(f"Cache de histórias em: {cache_dir}")
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor finalizado.")
        server.server_close()

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8000,
                        help='Porta do servidor (default: 8000)')
    parser.add_argument('--dir', default='.',
                        help='Diretório base para servir arquivos')
    parser.add_argument('--cache', default='story_cache',
                        help='Diretório do cache de histórias')
    
    args = parser.parse_args()
    run_server(args.port, args.dir, args.cache)