"""Simple static file server + Storyblok proxy.

Usage:
    python local_server_proxy.py --root "downloaded_site/kprverse.com" --port 3000

It serves files from the given root and proxies requests starting with /storyblok/
to the Storyblok CDN API (https://api.storyblok.com/v2/...). This keeps the
client code unchanged except that it should point proxyEndpoint to
http://localhost:3000/storyblok (we'll patch the saved HTML files to do that).

This uses only the requests library (already in requirements.txt).
"""
import argparse
import http.server
import socketserver
import urllib.parse
import requests
import os
import sys
from http import HTTPStatus
import json

class ProxyHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    # Directory root will be set by os.chdir in main
    # static story cache: mapping full_slug -> story dict
    story_cache = {}

    def do_GET(self):
        # If path starts with /storyblok/ then proxy to Storyblok API
        if self.path.startswith('/storyblok/'):
            self.handle_proxy()
        else:
            try:
                return super().do_GET()
            except ConnectionResetError:
                # client disconnected while we were sending a large file; ignore
                return

    def handle_proxy(self):
        # Remove leading /storyblok/
        parsed = urllib.parse.urlsplit(self.path)
        upstream_path = parsed.path[len('/storyblok/'):]
        # If the request is for Storyblok CDN stories, try to serve a local cached copy
        if upstream_path.startswith('cdn/stories/'):
            slug = upstream_path[len('cdn/stories/'):]
            # strip leading/trailing slashes
            slug = slug.strip('/')
            # First: check for prebuilt disk cache under ./story_cache/<encoded>.json
            try:
                encoded = urllib.parse.quote(slug, safe='')
                cache_dir = os.path.join(os.getcwd(), 'story_cache')
                cache_file = os.path.join(cache_dir, f"{encoded}.json")
                if os.path.exists(cache_file):
                    with open(cache_file, 'rb') as f:
                        data = f.read()
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json')
                    self.end_headers()
                    # serve raw file contents (already in {"story": ...} shape from builder)
                    try:
                        self.wfile.write(data)
                    except BrokenPipeError:
                        pass
                    return
                # fallback: if index.json exists, try to resolve via map
                index_file = os.path.join(cache_dir, 'index.json')
                if os.path.exists(index_file):
                    try:
                        with open(index_file, 'r', encoding='utf-8') as idxf:
                            idx = json.load(idxf)
                        mapped = idx.get('map', {}).get(slug)
                        if mapped:
                            mapped_path = os.path.join(cache_dir, mapped)
                            if os.path.exists(mapped_path):
                                with open(mapped_path, 'rb') as f:
                                    data = f.read()
                                self.send_response(200)
                                self.send_header('Content-Type', 'application/json')
                                self.end_headers()
                                try:
                                    self.wfile.write(data)
                                except BrokenPipeError:
                                    pass
                                return
                    except Exception:
                        pass
            except Exception:
                # Non-fatal -- continue to other lookup strategies
                pass

            # Try to find a matching saved page under current root that contains this slug
            found = self.find_local_story(slug)
            if found is not None:
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'story': found}).encode('utf-8'))
                return

        # Fallback: forward to upstream Storyblok API
        upstream_base = 'https://api.storyblok.com/v2/'
        upstream_url = urllib.parse.urljoin(upstream_base, upstream_path)
        if parsed.query:
            upstream_url = upstream_url + '?' + parsed.query

        try:
            # Forward headers selectively
            headers = {}
            for k, v in self.headers.items():
                # skip host to let requests set it correctly
                if k.lower() in ('host', 'accept-encoding', 'content-length', 'transfer-encoding'):
                    continue
                headers[k] = v

            resp = requests.get(upstream_url, headers=headers, stream=True, timeout=20)
            self.send_response(resp.status_code)
            # Copy response headers (filter hop-by-hop)
            excluded = set(['transfer-encoding', 'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization', 'te', 'trailers', 'upgrade'])
            for h, val in resp.headers.items():
                if h.lower() in excluded:
                    continue
                # Some headers are unsafe to send back as-is
                try:
                    self.send_header(h, val)
                except Exception:
                    pass
            self.end_headers()
            # Stream content
            for chunk in resp.iter_content(chunk_size=8192):
                if chunk:
                    try:
                        self.wfile.write(chunk)
                    except BrokenPipeError:
                        break
        except Exception as e:
            self.send_error(HTTPStatus.BAD_GATEWAY, f"Proxy error: {e}")

    def find_local_story(self, slug):
        # First check prebuilt cache
        if slug in self.story_cache:
            return self.story_cache[slug]

        # Fallback: scan files (existing behavior)
        patterns = [f'"full_slug":"{slug}"', f'"full_slug":"{slug.replace("/","\\u002F")}"']
        root = os.getcwd()
        for dirpath, dirnames, filenames in os.walk(root):
            for fn in filenames:
                # only inspect text files
                if fn.endswith((".html", ".js", ".json", "")):
                    fp = os.path.join(dirpath, fn)
                    try:
                        with open(fp, 'r', encoding='utf-8', errors='ignore') as f:
                            data = f.read()
                    except Exception:
                        continue
                    for pat in patterns:
                        idx = data.find(pat)
                        if idx != -1:
                            # attempt to extract JSON object containing this pat
                            obj_text = self.extract_json_object(data, idx)
                            if obj_text:
                                try:
                                    parsed = json.loads(obj_text)
                                    return parsed
                                except Exception:
                                    try:
                                        parsed = json.loads(obj_text.replace('\\u002F','/'))
                                        return parsed
                                    except Exception:
                                        continue
        return None

    @staticmethod
    def extract_stories_from_obj(obj):
        """Recursively scan a parsed JSON object and yield any dicts that look
        like a Storyblok story (contain 'full_slug'), or objects under 'story'.
        """
        if isinstance(obj, dict):
            # direct story
            if 'full_slug' in obj and isinstance(obj['full_slug'], str):
                yield obj
            # wrapper like {"story": {...}}
            if 'story' in obj and isinstance(obj['story'], dict) and 'full_slug' in obj['story']:
                yield obj['story']
            # recurse into values
            for v in obj.values():
                for s in ProxyHTTPRequestHandler.extract_stories_from_obj(v):
                    yield s
        elif isinstance(obj, list):
            for item in obj:
                for s in ProxyHTTPRequestHandler.extract_stories_from_obj(item):
                    yield s

    @staticmethod
    def build_static_story_cache(root_dir):
        """Scan files under root_dir for occurrences of full_slug and build a
        mapping full_slug -> story dict. Returns the mapping.
        This is best-effort and may miss some stories if the saved payload is
        minified in an unexpected way.
        """
        cache = {}
        for dirpath, dirnames, filenames in os.walk(root_dir):
            for fn in filenames:
                if not fn.endswith(('.html', '.js', '.json', '')):
                    continue
                fp = os.path.join(dirpath, fn)
                try:
                    with open(fp, 'r', encoding='utf-8', errors='ignore') as f:
                        data = f.read()
                except Exception:
                    continue
                # find all occurrences of the marker
                idx = 0
                while True:
                    found = data.find('"full_slug":"', idx)
                    if found == -1:
                        break
                    # find a preceding '{' and then perform brace matching
                    start = data.rfind('{', 0, found)
                    if start == -1:
                        idx = found + 12
                        continue
                    i = start
                    depth = 0
                    in_string = False
                    escape = False
                    end = None
                    while i < len(data):
                        ch = data[i]
                        if in_string:
                            if escape:
                                escape = False
                            elif ch == '\\':
                                escape = True
                            elif ch == '"':
                                in_string = False
                        else:
                            if ch == '"':
                                in_string = True
                            elif ch == '{':
                                depth += 1
                            elif ch == '}':
                                depth -= 1
                                if depth == 0:
                                    end = i+1
                                    break
                        i += 1
                    if end is None:
                        idx = found + 12
                        continue
                    obj_text = data[start:end]
                    try:
                        parsed = json.loads(obj_text)
                    except Exception:
                        try:
                            parsed = json.loads(obj_text.replace('\\u002F','/'))
                        except Exception:
                            idx = found + 12
                            continue
                    for story in ProxyHTTPRequestHandler.extract_stories_from_obj(parsed):
                        fs = story.get('full_slug')
                        if fs and fs not in cache:
                            cache[fs] = story
                    idx = found + 12
        return cache

    def extract_json_object(self, text, pos):
        """Find an object starting before pos by locating the previous '{' and
        doing brace matching forward. Returns the substring or None.
        """
        # find a '{' before pos
        start = text.rfind('{', 0, pos)
        if start == -1:
            return None
        i = start
        depth = 0
        in_string = False
        escape = False
        while i < len(text):
            ch = text[i]
            if in_string:
                if escape:
                    escape = False
                elif ch == '\\':
                    escape = True
                elif ch == '"':
                    in_string = False
            else:
                if ch == '"':
                    in_string = True
                elif ch == '{':
                    depth += 1
                elif ch == '}':
                    depth -= 1
                    if depth == 0:
                        return text[start:i+1]
            i += 1
        return None

    # Silence logging of 200s to keep output focused
    def log_message(self, format, *args):
        sys.stdout.write("%s - - [%s] %s\n" % (self.client_address[0], self.log_date_time_string(), format%args))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='downloaded_site/kprverse.com')
    parser.add_argument('--port', type=int, default=3000)
    args = parser.parse_args()

    if not os.path.isdir(args.root):
        print(f"Error: root directory not found: {args.root}")
        sys.exit(1)

    os.chdir(args.root)
    handler = ProxyHTTPRequestHandler
    # Build static story cache from saved pages (best-effort)
    try:
        cache = handler.build_static_story_cache(os.getcwd())
        handler.story_cache = cache
        print(f"Loaded story cache with {len(cache)} entries from {os.path.abspath(args.root)}")
    except Exception as e:
        print(f"Warning: failed to build story cache: {e}")
    with socketserver.ThreadingTCPServer(('0.0.0.0', args.port), handler) as httpd:
        print(f"Serving {os.path.abspath(args.root)} on http://localhost:{args.port} (static + /storyblok/* proxy to api.storyblok.com)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("Shutting down")

if __name__ == '__main__':
    main()
