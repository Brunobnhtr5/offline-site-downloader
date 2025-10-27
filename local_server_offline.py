#!/usr/bin/env python3
"""
local_server_offline.py - 100% Offline Static File Server

This is a completely offline static file server that serves downloaded sites
without any external dependencies or proxy fallbacks. It includes:

- Static file serving with proper MIME types
- Cache mapping for API endpoints
- SPA (Single Page Application) support
- Custom error pages
- Request logging and statistics
- No external network requests

Usage:
    python local_server_offline.py [options] --root SITE_DIR

Options:
    --root DIR              Root directory of offline site
    --port PORT            Port to serve on (default: 8000)
    --host HOST            Host to bind to (default: 0.0.0.0)
    --cache-dir DIR        Cache directory for API mapping (default: api_cache)
    --proxy-prefix PREFIX  URL prefix to map to cache (default: /api/)
    --spa-mode             Enable SPA mode (serve index.html for unknown routes)
    --enable-cors          Enable CORS headers
    --log-requests         Log all requests
    --custom-404 FILE      Custom 404 error page
"""

import os
import sys
import json
import logging
import argparse
import mimetypes
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse, unquote
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime
import threading
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class OfflineConfig:
    """Configuration for offline server"""
    
    def __init__(self, root_dir: Path, port: int = 8000, host: str = '0.0.0.0',
                 cache_dir: str = 'api_cache', proxy_prefix: str = '/api/',
                 spa_mode: bool = False, enable_cors: bool = False,
                 log_requests: bool = False, custom_404: Optional[Path] = None):
        self.root_dir = Path(root_dir)
        self.port = port
        self.host = host
        self.cache_dir = cache_dir
        self.proxy_prefix = proxy_prefix
        self.spa_mode = spa_mode
        self.enable_cors = enable_cors
        self.log_requests = log_requests
        self.custom_404 = custom_404
        
        # Statistics
        self.stats = {
            'requests_total': 0,
            'requests_200': 0,
            'requests_404': 0,
            'requests_500': 0,
            'cache_hits': 0,
            'cache_misses': 0,
            'start_time': datetime.now()
        }

class OfflineHTTPRequestHandler(BaseHTTPRequestHandler):
    """HTTP request handler for offline server"""
    
    def __init__(self, *args, config: OfflineConfig, **kwargs):
        self.config = config
        super().__init__(*args, **kwargs)
    
    def do_GET(self):
        """Handle GET requests"""
        self.config.stats['requests_total'] += 1
        
        try:
            # Parse URL
            parsed_path = urlparse(self.path)
            path = unquote(parsed_path.path)
            
            # Log request if enabled
            if self.config.log_requests:
                logging.info(f"GET {path} from {self.client_address[0]}")
            
            # Check if this is a cache request
            if path.startswith(self.config.proxy_prefix):
                self._handle_cache_request(path)
                return
            
            # Handle static file request
            self._handle_static_request(path)
            
        except Exception as e:
            logging.error(f"Error handling request {self.path}: {e}")
            self._send_error_response(500, f"Internal Server Error: {e}")
    
    def do_POST(self):
        """Handle POST requests (for API simulation)"""
        self.config.stats['requests_total'] += 1
        
        try:
            parsed_path = urlparse(self.path)
            path = unquote(parsed_path.path)
            
            if self.config.log_requests:
                logging.info(f"POST {path} from {self.client_address[0]}")
            
            # Check if this is a cache request
            if path.startswith(self.config.proxy_prefix):
                self._handle_cache_request(path)
                return
            
            # For other POST requests, return 404
            self._send_error_response(404, "Not Found")
            
        except Exception as e:
            logging.error(f"Error handling POST request {self.path}: {e}")
            self._send_error_response(500, f"Internal Server Error: {e}")
    
    def _handle_cache_request(self, path: str):
        """Handle requests to cached API endpoints"""
        try:
            # Remove proxy prefix
            cache_path = path[len(self.config.proxy_prefix):]
            
            # Try to find cached file
            cache_file = self._find_cache_file(cache_path)
            
            if cache_file and cache_file.exists():
                self.config.stats['cache_hits'] += 1
                self._serve_file(cache_file, 'application/json')
            else:
                self.config.stats['cache_misses'] += 1
                self._send_error_response(404, f"Cache miss for {cache_path}")
                
        except Exception as e:
            logging.error(f"Error handling cache request {path}: {e}")
            self._send_error_response(500, f"Cache error: {e}")
    
    def _find_cache_file(self, cache_path: str) -> Optional[Path]:
        """Find cache file for given path"""
        cache_dir = self.config.root_dir / self.config.cache_dir
        
        # Try direct path
        direct_path = cache_dir / f"{cache_path}.json"
        if direct_path.exists():
            return direct_path
        
        # Try URL-encoded path
        encoded_path = cache_dir / f"{cache_path.replace('/', '_')}.json"
        if encoded_path.exists():
            return encoded_path
        
        # Try index.json lookup
        index_file = cache_dir / 'index.json'
        if index_file.exists():
            try:
                with open(index_file, 'r', encoding='utf-8') as f:
                    index_data = json.load(f)
                
                # Look in files map
                if 'files' in index_data and cache_path in index_data['files']:
                    file_path = cache_dir / index_data['files'][cache_path]
                    if file_path.exists():
                        return file_path
                
                # Look in map field
                if 'map' in index_data and cache_path in index_data['map']:
                    file_path = cache_dir / index_data['map'][cache_path]
                    if file_path.exists():
                        return file_path
                        
            except Exception as e:
                logging.warning(f"Error reading cache index: {e}")
        
        return None
    
    def _handle_static_request(self, path: str):
        """Handle static file requests"""
        try:
            # Remove leading slash
            if path.startswith('/'):
                path = path[1:]
            
            # Security check - prevent directory traversal (but allow files with .. in name)
            if path.startswith('/') or '/../' in path or path.endswith('/..'):
                self._send_error_response(403, "Forbidden")
                return
            
            # Build full file path
            file_path = self.config.root_dir / path
            
            # Handle directory requests
            if file_path.is_dir():
                # Look for index files
                for index_file in ['index.html', 'index.htm']:
                    index_path = file_path / index_file
                    if index_path.exists():
                        self._serve_file(index_path)
                        return
                
                # If no index file, list directory (if enabled)
                self._send_directory_listing(file_path, path)
                return
            
            # Handle file requests
            if file_path.exists() and file_path.is_file():
                self._serve_file(file_path)
            else:
                # SPA mode - serve index.html for unknown routes
                if self.config.spa_mode:
                    index_file = self.config.root_dir / 'index.html'
                    if index_file.exists():
                        self._serve_file(index_file)
                        return
                
                self._send_error_response(404, "File Not Found")
                
        except Exception as e:
            logging.error(f"Error handling static request {path}: {e}")
            self._send_error_response(500, f"Static file error: {e}")
    
    def _serve_file(self, file_path: Path, content_type: Optional[str] = None):
        """Serve a file with appropriate headers"""
        try:
            # CORS headers will be added after send_response() to ensure a valid HTTP response
            # Determine content type
            if content_type is None:
                content_type, _ = mimetypes.guess_type(str(file_path))
                if content_type is None:
                    content_type = 'application/octet-stream'
            
            # Read file
            with open(file_path, 'rb') as f:
                content = f.read()

            # If serving HTML, inject local font override stylesheet link so the
            # browser loads local copies instead of hitting remote S3 URLs.
            # This is safer than editing every compiled HTML file and guarantees
            # offline-font resolution without relying on service workers.
            if content_type.startswith('text/html'):
                try:
                    text = content.decode('utf-8')
                    inject_tag = '<link rel="stylesheet" href="/local-font-overrides.css">'
                    if inject_tag not in text:
                        # Insert before </head> if present, otherwise prepend to body
                        if '</head>' in text:
                            text = text.replace('</head>', inject_tag + '\n</head>')
                        else:
                            text = inject_tag + '\n' + text
                        content = text.encode('utf-8')
                except Exception:
                    # If decoding fails, fall back to original bytes
                    pass
            
            # Send response
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(content)))
            
            # Add CORS headers if enabled
            if self.config.enable_cors:
                self.send_header('Access-Control-Allow-Origin', '*')
                self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
                self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            
            # Add cache headers for static files
            if not content_type.startswith('application/json'):
                self.send_header('Cache-Control', 'public, max-age=3600')
            
            self.end_headers()
            self.wfile.write(content)
            
            self.config.stats['requests_200'] += 1
            
        except Exception as e:
            logging.error(f"Error serving file {file_path}: {e}")
            self._send_error_response(500, f"File serving error: {e}")
    
    def _send_directory_listing(self, dir_path: Path, url_path: str):
        """Send directory listing (simple HTML)"""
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
        if status_code == 404:
            self.config.stats['requests_404'] += 1
        elif status_code == 500:
            self.config.stats['requests_500'] += 1
        
        # Try to serve custom error page
        if status_code == 404 and self.config.custom_404 and self.config.custom_404.exists():
            try:
                with open(self.config.custom_404, 'rb') as f:
                    content = f.read()
                
                self.send_response(404)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return
            except Exception:
                pass  # Fall through to default error page
        
        # Default error page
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
        if self.config.log_requests:
            logging.info(f"{self.client_address[0]} - {format % args}")

class OfflineServer:
    """Main offline server class"""
    
    def __init__(self, config: OfflineConfig):
        self.config = config
        self.server = None
        self.server_thread = None
        self.running = False
    
    def start(self):
        """Start the server"""
        try:
            # Create server
            handler = lambda *args, **kwargs: OfflineHTTPRequestHandler(*args, config=self.config, **kwargs)
            self.server = HTTPServer((self.config.host, self.config.port), handler)
            
            # Start server in background thread
            self.server_thread = threading.Thread(target=self._run_server, daemon=True)
            self.server_thread.start()
            
            self.running = True
            
            print(f"Offline server started on http://{self.config.host}:{self.config.port}")
            print(f"Serving files from: {self.config.root_dir}")
            print(f"Cache directory: {self.config.cache_dir}")
            print(f"API prefix: {self.config.proxy_prefix}")
            print(f"SPA mode: {'enabled' if self.config.spa_mode else 'disabled'}")
            print(f"CORS: {'enabled' if self.config.enable_cors else 'disabled'}")
            print("\nPress Ctrl+C to stop the server")
            
        except Exception as e:
            logging.error(f"Failed to start server: {e}")
            raise
    
    def _run_server(self):
        """Run the server (called in background thread)"""
        try:
            self.server.serve_forever()
        except Exception as e:
            logging.error(f"Server error: {e}")
    
    def stop(self):
        """Stop the server"""
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.running = False
            print("\nServer stopped")
    
    def get_stats(self) -> Dict:
        """Get server statistics"""
        uptime = datetime.now() - self.config.stats['start_time']
        
        return {
            'uptime_seconds': uptime.total_seconds(),
            'uptime_formatted': str(uptime).split('.')[0],
            'requests_total': self.config.stats['requests_total'],
            'requests_200': self.config.stats['requests_200'],
            'requests_404': self.config.stats['requests_404'],
            'requests_500': self.config.stats['requests_500'],
            'cache_hits': self.config.stats['cache_hits'],
            'cache_misses': self.config.stats['cache_misses'],
            'cache_hit_rate': (
                self.config.stats['cache_hits'] / 
                max(1, self.config.stats['cache_hits'] + self.config.stats['cache_misses'])
            ) * 100
        }
    
    def print_stats(self):
        """Print server statistics"""
        stats = self.get_stats()
        
        print("\n" + "="*50)
        print("SERVER STATISTICS")
        print("="*50)
        print(f"Uptime: {stats['uptime_formatted']}")
        print(f"Total requests: {stats['requests_total']}")
        print(f"Successful (200): {stats['requests_200']}")
        print(f"Not found (404): {stats['requests_404']}")
        print(f"Server errors (500): {stats['requests_500']}")
        print(f"Cache hits: {stats['cache_hits']}")
        print(f"Cache misses: {stats['cache_misses']}")
        print(f"Cache hit rate: {stats['cache_hit_rate']:.1f}%")
        print("="*50)

def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('--root', type=Path, required=True,
                       help='Root directory of offline site')
    parser.add_argument('--port', type=int, default=8000,
                       help='Port to serve on (default: 8000)')
    parser.add_argument('--host', default='0.0.0.0',
                       help='Host to bind to (default: 0.0.0.0)')
    parser.add_argument('--cache-dir', default='api_cache',
                       help='Cache directory for API mapping')
    parser.add_argument('--proxy-prefix', default='/api/',
                       help='URL prefix to map to cache')
    parser.add_argument('--spa-mode', action='store_true',
                       help='Enable SPA mode (serve index.html for unknown routes)')
    parser.add_argument('--enable-cors', action='store_true',
                       help='Enable CORS headers')
    parser.add_argument('--log-requests', action='store_true',
                       help='Log all requests')
    parser.add_argument('--custom-404', type=Path,
                       help='Custom 404 error page')
    
    args = parser.parse_args()
    
    # Validate arguments
    if not args.root.exists() or not args.root.is_dir():
        print(f"Error: Root directory not found: {args.root}")
        sys.exit(1)
    
    # Create configuration
    config = OfflineConfig(
        root_dir=args.root,
        port=args.port,
        host=args.host,
        cache_dir=args.cache_dir,
        proxy_prefix=args.proxy_prefix,
        spa_mode=args.spa_mode,
        enable_cors=args.enable_cors,
        log_requests=args.log_requests,
        custom_404=args.custom_404
    )
    
    # Create and start server
    server = OfflineServer(config)
    
    try:
        server.start()
        
        # Keep server running
        while server.running:
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.stop()
        server.print_stats()
    
    except Exception as e:
        logging.error(f"Server error: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()