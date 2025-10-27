"""Patch saved HTML files to point Storyblok proxyEndpoint to local proxy.

This script walks all files under downloaded_site/kprverse.com and replaces
occurrences of the production proxy endpoint URL with http://localhost:3000/storyblok
and also replaces any occurrence of the production domain in the token (optional).

Run from repository root:
    python patch_proxy_endpoint.py
"""
import os
import io

ROOT = os.path.join('downloaded_site', 'kprverse.com')
PROD = 'https://3sr17t6r2g.execute-api.us-east-1.amazonaws.com/storyblok'
# some saved files use escaped slashes (\u002F). We'll replace both plain and escaped forms
PROD_ESCAPED = 'https:\\u002F\\u002F3sr17t6r2g.execute-api.us-east-1.amazonaws.com\\u002Fstoryblok'
LOCAL = 'http://localhost:3000/storyblok'
LOCAL_ESCAPED = 'http:\\u002F\\u002Flocalhost:3000\\u002Fstoryblok'

count = 0
for dirpath, dirnames, filenames in os.walk(ROOT):
    for fn in filenames:
        # Only patch text files (HTML/JS) - skip binary-ish
        if fn.lower().endswith(('.html', '.js', '')) or True:
            fp = os.path.join(dirpath, fn)
            try:
                with io.open(fp, 'r', encoding='utf-8') as f:
                    data = f.read()
            except Exception:
                continue
            patched = False
            if PROD in data:
                data = data.replace(PROD, LOCAL)
                patched = True
            if PROD_ESCAPED in data:
                data = data.replace(PROD_ESCAPED, LOCAL_ESCAPED)
                patched = True
            if patched:
                with io.open(fp, 'w', encoding='utf-8') as f:
                    f.write(data)
                count += 1
print(f'Patched {count} files (replaced production proxy endpoint with {LOCAL})')
