#!/usr/bin/env python3
import http.server
import socketserver
import os
import json
from pathlib import Path
import mimetypes
import urllib.parse

class ImprovedHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        # Add CORS headers to every response
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', '*')
        self.send_header('Cross-Origin-Embedder-Policy', 'require-corp')
        self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
        self.send_header('Cross-Origin-Resource-Policy', 'cross-origin')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        # Parse the path
        parsed_path = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed_path.path)

        # Handle API requests
        if path.startswith('/api/'):
            self.handle_api_request(path)
            return

        # For all other requests
        try:
            # Remove leading slash and normalize path
            path = path[1:] if path.startswith('/') else path
            
            # Default to index.html
            if not path or path == '/':
                path = 'index.html'

            # Try to find the file in downloaded site directory
            file_path = Path('downloaded_site/downloaded') / path

            # Special handling for _nuxt files
            if path.startswith('_nuxt/') and not file_path.exists():
                self.send_response(200)
                self.send_header('Content-Type', 'application/javascript')
                self.end_headers()
                self.wfile.write(b'') # Send empty response for missing _nuxt files
                return

            # If file doesn't exist, try to serve index.html (SPA mode)
            if not file_path.exists():
                file_path = Path('downloaded_site/downloaded/index.html')

            # Read and serve the file
            with open(file_path, 'rb') as f:
                content = f.read()

            # Send response
            self.send_response(200)
            content_type = mimetypes.guess_type(str(file_path))[0] or 'application/octet-stream'
            
            # Special handling for certain file types
            if file_path.suffix == '.woff':
                content_type = 'font/woff'
            elif file_path.suffix == '.woff2':
                content_type = 'font/woff2'
            
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(content)))
            
            # Cache control for static assets
            if any(path.startswith(prefix) for prefix in ['_nuxt/', 'assets/', 'static/']):
                self.send_header('Cache-Control', 'public, max-age=31536000')
            
            self.end_headers()
            self.wfile.write(content)

        except Exception as e:
            print(f"Error serving {path}: {str(e)}")
            self.send_error(404, f"File not found: {path}")

    def handle_api_request(self, path):
        try:
            # Remove /api/ prefix
            api_path = path[5:]
            cache_file = Path('downloaded_site/api_cache') / f"{api_path}.json"

            # Try alternative path if the first one doesn't exist
            if not cache_file.exists():
                cache_file = Path('downloaded_site/api_cache') / f"_{api_path}.json"

            if cache_file.exists():
                with open(cache_file, 'rb') as f:
                    content = f.read()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            else:
                # Return empty JSON object for missing API endpoints
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{}')
        except Exception as e:
            print(f"Error handling API request {path}: {str(e)}")
            self.send_error(500, f"API Error: {str(e)}")

def run_server(port=8000):
    # Change to the correct directory
    os.chdir(r"D:\Nova pasta (2)")
    
    # Add common MIME types
    mimetypes.add_type('application/javascript', '.js')
    mimetypes.add_type('text/css', '.css')
    mimetypes.add_type('font/woff', '.woff')
    mimetypes.add_type('font/woff2', '.woff2')
    
    # Create and start the server
    Handler = ImprovedHTTPRequestHandler
    httpd = socketserver.TCPServer(("", port), Handler)
    
    print(f"Serving at port {port}")
    print(f"Root directory: {os.getcwd()}")
    print("Press Ctrl+C to stop the server")
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        httpd.shutdown()

if __name__ == '__main__':
    run_server(8000)