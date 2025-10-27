#!/usr/bin/env python3
"""
local_server_storyblok_offline.py - Servidor Offline com Cache do Storyblok

Este servidor resolve o problema do "LOADING - 0%" interceptando
as requisições do Storyblok e servindo conteúdo local do cache.

Funcionalidades:
- Serve arquivos estáticos do site
- Intercepta requisições /storyblok/cdn/stories/
- Serve conteúdo do cache local story_cache/
- Suporte completo offline
- CORS habilitado para sites dinâmicos

Usage:
    python local_server_storyblok_offline.py --root downloaded_site/downloaded --port 8000
"""

import http.server
import socketserver
import json
import os
import urllib.parse
import mimetypes
import argparse
import logging
from pathlib import Path
from typing import Optional, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class StoryblokOfflineHandler(http.server.SimpleHTTPRequestHandler):
    """Handler que intercepta requisições do Storyblok e serve cache local"""
    
    def __init__(self, *args, story_cache_dir: Optional[Path] = None, **kwargs):
        self.story_cache_dir = story_cache_dir or Path('story_cache')
        super().__init__(*args, **kwargs)
    
    def do_GET(self):
        """Handle GET requests"""
        try:
            # Parse URL
            parsed_path = urllib.parse.urlparse(self.path)
            path = parsed_path.path
            
            # Log request
            logging.info(f"GET {path}")
            
            # Check if this is a Storyblok API request
            if path.startswith('/storyblok/cdn/stories/'):
                self._handle_storyblok_request(path)
                return
            
            # Check if this is a general API request
            if path.startswith('/api/'):
                self._handle_api_request(path)
                return
            
            # Handle static file request
            self._handle_static_request(path)
            
        except Exception as e:
            logging.error(f"Error handling request {self.path}: {e}")
            self._send_error_response(500, f"Internal Server Error: {e}")
    
    def do_POST(self):
        """Handle POST requests"""
        try:
            parsed_path = urllib.parse.urlparse(self.path)
            path = parsed_path.path
            
            logging.info(f"POST {path}")
            
            # Handle API requests
            if path.startswith('/api/') or path.startswith('/storyblok/'):
                self._handle_api_request(path)
                return
            
            # For other POST requests, return 404
            self._send_error_response(404, "Not Found")
            
        except Exception as e:
            logging.error(f"Error handling POST request {self.path}: {e}")
            self._send_error_response(500, f"Internal Server Error: {e}")
    
    def _handle_storyblok_request(self, path: str):
        """Handle Storyblok API requests"""
        try:
            # Extract story path from URL
            # Example: /storyblok/cdn/stories/home -> home
            story_path = path.replace('/storyblok/cdn/stories/', '').strip('/')
            
            if not story_path:
                story_path = 'home'  # Default to home page
            
            # Try to find cached story
            cache_file = self._find_story_cache_file(story_path)
            
            if cache_file and cache_file.exists():
                logging.info(f"✅ Serving cached story: {story_path}")
                self._serve_json_file(cache_file)
            else:
                logging.warning(f"⚠️ Story not found in cache: {story_path}")
                # Return empty story structure
                self._serve_empty_story(story_path)
                
        except Exception as e:
            logging.error(f"Error handling Storyblok request {path}: {e}")
            self._send_error_response(500, f"Storyblok error: {e}")
    
    def _handle_api_request(self, path: str):
        """Handle general API requests"""
        try:
            # Remove /api/ prefix
            api_path = path.replace('/api/', '').strip('/')
            
            # Try to find in api_cache
            cache_file = self._find_api_cache_file(api_path)
            
            if cache_file and cache_file.exists():
                logging.info(f"✅ Serving cached API: {api_path}")
                self._serve_json_file(cache_file)
            else:
                logging.warning(f"⚠️ API not found in cache: {api_path}")
                self._send_error_response(404, f"API not found: {api_path}")
                
        except Exception as e:
            logging.error(f"Error handling API request {path}: {e}")
            self._send_error_response(500, f"API error: {e}")
    
    def _find_story_cache_file(self, story_path: str) -> Optional[Path]:
        """Find story cache file"""
        # Try different file naming patterns
        patterns = [
            f"{story_path}.json",
            f"{story_path.replace('/', '_')}.json",
            f"{story_path.replace('/', '-')}.json",
            "index.json" if story_path == "home" else None
        ]
        
        for pattern in patterns:
            if pattern:
                cache_file = self.story_cache_dir / pattern
                if cache_file.exists():
                    return cache_file
        
        # Try to find in subdirectories
        if '/' in story_path:
            parts = story_path.split('/')
            for i in range(len(parts)):
                sub_path = '/'.join(parts[:i+1])
                cache_file = self.story_cache_dir / f"{sub_path}.json"
                if cache_file.exists():
                    return cache_file
        
        return None
    
    def _find_api_cache_file(self, api_path: str) -> Optional[Path]:
        """Find API cache file"""
        api_cache_dir = Path('api_cache')
        
        # Try different file naming patterns
        patterns = [
            f"{api_path}.json",
            f"{api_path.replace('/', '_')}.json",
            f"{api_path.replace('/', '-')}.json"
        ]
        
        for pattern in patterns:
            cache_file = api_cache_dir / pattern
            if cache_file.exists():
                return cache_file
        
        return None
    
    def _serve_json_file(self, file_path: Path):
        """Serve JSON file with proper headers"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Parse and validate JSON
            try:
                json_data = json.loads(content)
            except json.JSONDecodeError:
                logging.warning(f"Invalid JSON in {file_path}")
                self._send_error_response(500, "Invalid JSON data")
                return
            
            # Send response
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
            self.send_header('Cache-Control', 'public, max-age=3600')
            self.end_headers()
            
            self.wfile.write(content.encode('utf-8'))
            
        except Exception as e:
            logging.error(f"Error serving JSON file {file_path}: {e}")
            self._send_error_response(500, f"File serving error: {e}")
    
    def _serve_empty_story(self, story_path: str):
        """Serve empty story structure when cache is not found"""
        empty_story = {
            "story": {
                "id": 0,
                "name": story_path,
                "slug": story_path,
                "content": {
                    "component": "page",
                    "title": f"Story: {story_path}",
                    "body": f"This is a placeholder for the story '{story_path}'. The actual content is not available in the cache."
                },
                "created_at": "2023-01-01T00:00:00.000Z",
                "published_at": "2023-01-01T00:00:00.000Z",
                "full_slug": story_path,
                "is_startpage": story_path == "home"
            },
            "cv": 1234567890,
            "rels": [],
            "links": []
        }
        
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.end_headers()
        
        self.wfile.write(json.dumps(empty_story, indent=2).encode('utf-8'))
    
    def _handle_static_request(self, path: str):
        """Handle static file requests"""
        try:
            # Remove leading slash
            if path.startswith('/'):
                path = path[1:]
            
            # Security check
            if '/../' in path or path.startswith('/'):
                self._send_error_response(403, "Forbidden")
                return
            
            # Build file path
            file_path = Path(path)
            
            # Handle directory requests
            if file_path.is_dir():
                # Look for index files
                for index_file in ['index.html', 'index.htm']:
                    index_path = file_path / index_file
                    if index_path.exists():
                        self._serve_static_file(index_path)
                        return
                
                # If no index file, list directory
                self._send_directory_listing(file_path, path)
                return
            
            # Handle file requests
            if file_path.exists() and file_path.is_file():
                self._serve_static_file(file_path)
            else:
                # SPA mode - serve index.html for unknown routes
                index_file = Path('index.html')
                if index_file.exists():
                    self._serve_static_file(index_file)
                    return
                
                self._send_error_response(404, "File Not Found")
                
        except Exception as e:
            logging.error(f"Error handling static request {path}: {e}")
            self._send_error_response(500, f"Static file error: {e}")
    
    def _serve_static_file(self, file_path: Path):
        """Serve static file with proper MIME type"""
        try:
            # Determine MIME type
            mime_type, _ = mimetypes.guess_type(str(file_path))
            if mime_type is None:
                mime_type = 'application/octet-stream'
            
            # Read file
            with open(file_path, 'rb') as f:
                content = f.read()
            
            # Send response
            self.send_response(200)
            self.send_header('Content-Type', mime_type)
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Cache-Control', 'public, max-age=3600')
            self.end_headers()
            
            self.wfile.write(content)
            
        except Exception as e:
            logging.error(f"Error serving static file {file_path}: {e}")
            self._send_error_response(500, f"File serving error: {e}")
    
    def _send_directory_listing(self, dir_path: Path, url_path: str):
        """Send directory listing"""
        try:
            files = []
            for item in sorted(dir_path.iterdir()):
                if item.is_file():
                    files.append(f'<li><a href="/{url_path}/{item.name}">{item.name}</a></li>')
                elif item.is_dir():
                    files.append(f'<li><a href="/{url_path}/{item.name}/">{item.name}/</a></li>')
            
            html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>Directory listing for /{url_path}</title>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 40px; }}
                    ul {{ list-style-type: none; padding: 0; }}
                    li {{ margin: 5px 0; }}
                    a {{ text-decoration: none; color: #0066cc; }}
                    a:hover {{ text-decoration: underline; }}
                </style>
            </head>
            <body>
                <h1>Directory listing for /{url_path}</h1>
                <ul>
                    {''.join(files)}
                </ul>
            </body>
            </html>
            """
            
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(html.encode('utf-8'))))
            self.end_headers()
            self.wfile.write(html.encode('utf-8'))
            
        except Exception as e:
            logging.error(f"Error generating directory listing: {e}")
            self._send_error_response(500, "Directory listing error")
    
    def _send_error_response(self, status_code: int, message: str):
        """Send error response"""
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Error {status_code}</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; text-align: center; }}
                h1 {{ color: #cc0000; }}
                p {{ color: #666; }}
            </style>
        </head>
        <body>
            <h1>Error {status_code}</h1>
            <p>{message}</p>
            <p><a href="/">Go to homepage</a></p>
        </body>
        </html>
        """
        
        self.send_response(status_code)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(html.encode('utf-8'))))
        self.end_headers()
        self.wfile.write(html.encode('utf-8'))
    
    def log_message(self, format, *args):
        """Override to use our logging system"""
        logging.info(f"{self.client_address[0]} - {format % args}")

def main():
    """Main function"""
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('--root', type=Path, required=True,
                       help='Root directory of offline site')
    parser.add_argument('--port', type=int, default=8000,
                       help='Port to serve on (default: 8000)')
    parser.add_argument('--host', default='0.0.0.0',
                       help='Host to bind to (default: 0.0.0.0)')
    parser.add_argument('--story-cache', type=Path, default='story_cache',
                       help='Story cache directory (default: story_cache)')
    parser.add_argument('--api-cache', type=Path, default='api_cache',
                       help='API cache directory (default: api_cache)')
    
    args = parser.parse_args()
    
    # Change to root directory
    os.chdir(args.root)
    
    # Validate directories
    if not args.root.exists():
        logging.error(f"Root directory not found: {args.root}")
        return 1
    
    if not args.story_cache.exists():
        logging.warning(f"Story cache directory not found: {args.story_cache}")
        logging.info("Creating empty story cache directory...")
        args.story_cache.mkdir(exist_ok=True)
    
    if not args.api_cache.exists():
        logging.warning(f"API cache directory not found: {args.api_cache}")
        logging.info("Creating empty API cache directory...")
        args.api_cache.mkdir(exist_ok=True)
    
    # Create handler with cache directories
    handler = lambda *args, **kwargs: StoryblokOfflineHandler(
        *args, 
        story_cache_dir=args.story_cache,
        **kwargs
    )
    
    # Start server
    with socketserver.TCPServer((args.host, args.port), handler) as httpd:
        logging.info(f"🚀 Storyblok Offline Server started!")
        logging.info(f"📁 Serving from: {args.root}")
        logging.info(f"📚 Story cache: {args.story_cache}")
        logging.info(f"💾 API cache: {args.api_cache}")
        logging.info(f"🌐 URL: http://{args.host}:{args.port}")
        logging.info(f"🔓 CORS: Enabled")
        logging.info(f"📱 SPA Mode: Enabled")
        logging.info("\nPress Ctrl+C to stop the server")
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            logging.info("\n🛑 Server stopped by user")
            return 0
        except Exception as e:
            logging.error(f"Server error: {e}")
            return 1

if __name__ == '__main__':
    exit(main())
