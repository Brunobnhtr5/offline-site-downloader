#!/usr/bin/env python3
import http.server
import socketserver
import os
import json
from pathlib import Path
import mimetypes

class SimpleHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        # Add CORS headers
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', '*')
        
        # If it's an API request
        if self.path.startswith('/api/'):
            cache_path = self.path[5:]  # Remove /api/
            cache_file = Path('downloaded_site/api_cache') / f"{cache_path}.json"
            
            if cache_file.exists():
                with open(cache_file, 'rb') as f:
                    content = f.read()
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return
        
        # For all other requests
        try:
            # Remove leading slash
            path = self.path[1:] if self.path.startswith('/') else self.path
            
            # Default to index.html
            if not path or path == '/':
                path = 'index.html'
            
            file_path = Path('downloaded_site/downloaded') / path
            
            # If file doesn't exist, serve index.html (SPA mode)
            if not file_path.exists():
                file_path = Path('downloaded_site/downloaded/index.html')
            
            # Read and serve the file
            with open(file_path, 'rb') as f:
                content = f.read()
            
            content_type = mimetypes.guess_type(str(file_path))[0] or 'application/octet-stream'
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            
        except Exception as e:
            self.send_error(500, f"Error: {str(e)}")

# Change to the correct directory
os.chdir(r"D:\Nova pasta (2)")

# Create and start the server
PORT = 8000
Handler = SimpleHTTPRequestHandler
httpd = socketserver.TCPServer(("", PORT), Handler)

print(f"Serving at port {PORT}")
print(f"Root directory: {os.getcwd()}")
httpd.serve_forever()