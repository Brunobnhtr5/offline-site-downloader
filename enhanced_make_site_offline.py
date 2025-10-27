#!/usr/bin/env python3
"""
enhanced_make_site_offline.py - Enhanced tool for making downloaded sites work offline

This is an enhanced version of make_site_offline.py that serves as the central tool for
post-processing downloaded sites to make them work 100% offline.

Key Features:
- Detailed analysis and reporting of external dependencies
- Generic link patching for any site structure
- Comprehensive tracker removal
- Automatic font and CDN library localization
- Dead link detection and cleanup
- Post-patch verification

Usage:
    python enhanced_make_site_offline.py [options] --root SITE_DIR --site-base ORIGINAL_URL

Options:
    --root DIR              Root directory of downloaded site
    --site-base URL        Original site URL for rewriting absolute paths
    --apply                Apply changes (default is dry-run)
    --remove-tracking      Remove common analytics/tracking scripts
    --report FILE         Output analysis report (default: offline_report.json)
    --download-fonts      Try to download and localize Google Fonts
    --download-cdn-libs   Try to download common CDN libraries
    --remove-comments     Remove HTML/CSS/JS comments
    --remove-dead-links   Remove links to non-existent local files
    --verify-patch        Run verification after patching
    --deep-scan          Perform deep scan of all file types
"""

import os
import re
import json
import logging
import requests
import argparse
from pathlib import Path
from typing import Dict, List, Set, Tuple, Optional
from urllib.parse import urljoin, urlparse, unquote
from bs4 import BeautifulSoup
from dataclasses import dataclass, field
import mimetypes
import hashlib
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

@dataclass
class ExternalDependency:
    """Represents an external dependency found in the site"""
    url: str
    type: str  # 'api', 'cdn', 'font', 'image', 'widget', 'iframe', 'tracker'
    location: str  # file path where it was found
    context: str  # surrounding context (tag, attribute, etc.)
    severity: str  # 'critical', 'warning', 'info'
    localizable: bool = False
    local_path: Optional[str] = None

@dataclass
class OfflineConfig:
    """Configuration for offline processing"""
    root_dir: Path
    site_base: str
    apply: bool = False
    remove_tracking: bool = False
    download_fonts: bool = False
    download_cdn_libs: bool = False
    remove_comments: bool = False
    remove_dead_links: bool = False
    verify_patch: bool = False
    deep_scan: bool = False
    report_file: Path = Path('offline_report.json')
    
    def __post_init__(self):
        self.root_dir = Path(self.root_dir)
        self.report_file = Path(self.report_file)

# Enhanced tracking patterns
TRACKING_PATTERNS = [
    # Google Analytics & Tag Manager
    r'https?://www\.googletagmanager\.com/gtm\.js\?id=.*',
    r'https?://www\.google-analytics\.com/analytics\.js',
    r'https?://www\.googletagservices\.com/tag/js/gpt\.js',
    r'https?://www\.google-analytics\.com/gtag/js\?id=.*',
    r'https?://www\.google-analytics\.com/collect\?.*',
    
    # Facebook
    r'https?://connect\.facebook\.net/.*',
    r'https?://www\.facebook\.com/tr\?.*',
    
    # Twitter
    r'https?://platform\.twitter\.com/widgets\.js',
    r'https?://cdn\.syndication\.twitter\.com/.*',
    
    # Other analytics
    r'https?://static\.hotjar\.com/.*',
    r'https?://cdn\.heapanalytics\.com/.*',
    r'https?://js\.hs-scripts\.com/.*',
    r'https?://cdn\.segment\.com/.*',
    r'https?://cdn\.amplitude\.com/.*',
    r'https?://cdn\.mixpanel\.com/.*',
    
    # Comments patterns
    r'<!-- Google Tag Manager -->.*?<!-- End Google Tag Manager -->',
    r'<!-- Facebook Pixel Code -->.*?<!-- End Facebook Pixel Code -->',
    r'<!-- Hotjar Tracking Code -->.*?<!-- End Hotjar -->',
]

# CDN libraries with download strategies
CDN_LIBRARIES = {
    'jquery': {
        'patterns': [
            r'https?://code\.jquery\.com/jquery-.*?\.min\.js',
            r'https?://ajax\.googleapis\.com/ajax/libs/jquery/.*?/jquery\.min\.js'
        ],
        'local_dir': 'js/lib/jquery',
        'download_url': 'https://code.jquery.com/jquery-3.6.0.min.js'
    },
    'bootstrap': {
        'patterns': [
            r'https?://stackpath\.bootstrapcdn\.com/bootstrap/.*?/css/bootstrap\.min\.css',
            r'https?://stackpath\.bootstrapcdn\.com/bootstrap/.*?/js/bootstrap\.min\.js',
            r'https?://cdn\.jsdelivr\.net/npm/bootstrap@.*?/dist/css/bootstrap\.min\.css'
        ],
        'local_dir': 'js/lib/bootstrap',
        'download_url': 'https://stackpath.bootstrapcdn.com/bootstrap/5.1.3/css/bootstrap.min.css'
    },
    'fontawesome': {
        'patterns': [
            r'https?://use\.fontawesome\.com/.*?\.js',
            r'https?://cdnjs\.cloudflare\.com/ajax/libs/font-awesome/.*?/css/all\.min\.css'
        ],
        'local_dir': 'css/lib/fontawesome',
        'download_url': 'https://use.fontawesome.com/releases/v5.15.4/js/all.js'
    },
    'lodash': {
        'patterns': [
            r'https?://cdn\.jsdelivr\.net/npm/lodash@.*?/lodash\.min\.js',
            r'https?://cdnjs\.cloudflare\.com/ajax/libs/lodash\.js/.*?/lodash\.min\.js'
        ],
        'local_dir': 'js/lib/lodash',
        'download_url': 'https://cdn.jsdelivr.net/npm/lodash@4.17.21/lodash.min.js'
    }
}

class DependencyAnalyzer:
    """Analyzes external dependencies in downloaded site"""
    
    def __init__(self, config: OfflineConfig):
        self.config = config
        self.dependencies: List[ExternalDependency] = []
        self.local_files: Set[str] = set()
        self._scan_local_files()
    
    def _scan_local_files(self):
        """Scan all local files to build a map of what's available"""
        for root, dirs, files in os.walk(self.config.root_dir):
            for file in files:
                rel_path = os.path.relpath(os.path.join(root, file), self.config.root_dir)
                # Normalize path separators
                rel_path = rel_path.replace('\\', '/')
                self.local_files.add(rel_path)
                self.local_files.add(f'/{rel_path}')  # Also add with leading slash
    
    def analyze_file(self, file_path: Path) -> List[ExternalDependency]:
        """Analyze a single file for external dependencies"""
        dependencies = []
        
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
        except Exception as e:
            logging.warning(f"Could not read {file_path}: {e}")
            return dependencies
        
        rel_path = str(file_path.relative_to(self.config.root_dir))
        
        # Analyze based on file type
        if file_path.suffix.lower() in ['.html', '.htm']:
            dependencies.extend(self._analyze_html(content, rel_path))
        elif file_path.suffix.lower() == '.css':
            dependencies.extend(self._analyze_css(content, rel_path))
        elif file_path.suffix.lower() == '.js':
            dependencies.extend(self._analyze_js(content, rel_path))
        
        return dependencies
    
    def _analyze_html(self, content: str, file_path: str) -> List[ExternalDependency]:
        """Analyze HTML content for external dependencies"""
        dependencies = []
        
        try:
            soup = BeautifulSoup(content, 'html.parser')
        except Exception as e:
            logging.warning(f"Could not parse HTML in {file_path}: {e}")
            return dependencies
        
        # Check all elements with src/href attributes
        for tag in soup.find_all(['script', 'link', 'img', 'iframe', 'source', 'embed', 'object']):
            for attr in ['src', 'href', 'data-src', 'data-href']:
                url = tag.get(attr)
                if url and self._is_external_url(url):
                    dep_type = self._classify_dependency(url, tag.name)
                    severity = self._get_severity(dep_type, url)
                    localizable = self._is_localizable(url, dep_type)
                    
                    dependencies.append(ExternalDependency(
                        url=url,
                        type=dep_type,
                        location=file_path,
                        context=f"<{tag.name}> {attr}",
                        severity=severity,
                        localizable=localizable
                    ))
        
        # Check inline styles
        for tag in soup.find_all(style=True):
            style_deps = self._analyze_css(tag['style'], file_path)
            dependencies.extend(style_deps)
        
        # Check tracking patterns
        if self.config.remove_tracking:
            for pattern in TRACKING_PATTERNS:
                if re.search(pattern, content, re.IGNORECASE | re.DOTALL):
                    dependencies.append(ExternalDependency(
                        url=f"pattern:{pattern}",
                        type='tracker',
                        location=file_path,
                        context='inline script/comment',
                        severity='critical',
                        localizable=False
                    ))
        
        return dependencies
    
    def _analyze_css(self, content: str, file_path: str) -> List[ExternalDependency]:
        """Analyze CSS content for external dependencies"""
        dependencies = []
        
        # Find @import statements
        import_pattern = r'@import\s+(?:url\()?["\']?([^"\')\s]+)["\']?\)?'
        for match in re.finditer(import_pattern, content, re.IGNORECASE):
            url = match.group(1)
            if self._is_external_url(url):
                dep_type = self._classify_dependency(url, 'link')
                severity = self._get_severity(dep_type, url)
                localizable = self._is_localizable(url, dep_type)
                
                dependencies.append(ExternalDependency(
                    url=url,
                    type=dep_type,
                    location=file_path,
                    context='@import',
                    severity=severity,
                    localizable=localizable
                ))
        
        # Find url() functions
        url_pattern = r'url\(["\']?([^"\')\s]+)["\']?\)'
        for match in re.finditer(url_pattern, content, re.IGNORECASE):
            url = match.group(1)
            if self._is_external_url(url):
                dep_type = self._classify_dependency(url, 'img')
                severity = self._get_severity(dep_type, url)
                localizable = self._is_localizable(url, dep_type)
                
                dependencies.append(ExternalDependency(
                    url=url,
                    type=dep_type,
                    location=file_path,
                    context='url()',
                    severity=severity,
                    localizable=localizable
                ))
        
        return dependencies
    
    def _analyze_js(self, content: str, file_path: str) -> List[ExternalDependency]:
        """Analyze JavaScript content for external dependencies"""
        dependencies = []
        
        # Find fetch/XMLHttpRequest calls
        fetch_patterns = [
            r'fetch\(["\']([^"\']+)["\']\)',
            r'XMLHttpRequest\(\)\.open\(["\']GET["\'],\s*["\']([^"\']+)["\']',
            r'\.get\(["\']([^"\']+)["\']\)',
            r'\.post\(["\']([^"\']+)["\']\)'
        ]
        
        for pattern in fetch_patterns:
            for match in re.finditer(pattern, content):
                url = match.group(1)
                if self._is_external_url(url):
                    dependencies.append(ExternalDependency(
                        url=url,
                        type='api',
                        location=file_path,
                        context='fetch/XHR call',
                        severity='critical',
                        localizable=False
                    ))
        
        # Find dynamic imports
        import_pattern = r'import\(["\']([^"\']+)["\']\)'
        for match in re.finditer(import_pattern, content):
            url = match.group(1)
            if self._is_external_url(url):
                dep_type = self._classify_dependency(url, 'script')
                severity = self._get_severity(dep_type, url)
                localizable = self._is_localizable(url, dep_type)
                
                dependencies.append(ExternalDependency(
                    url=url,
                    type=dep_type,
                    location=file_path,
                    context='dynamic import',
                    severity=severity,
                    localizable=localizable
                ))
        
        return dependencies
    
    def _is_external_url(self, url: str) -> bool:
        """Check if URL is external to the site"""
        if not url or url.startswith('#') or url.startswith('data:'):
            return False
        
        try:
            parsed = urlparse(url)
            site_parsed = urlparse(self.config.site_base)
            
            # Relative URLs are not external
            if not parsed.netloc:
                return False
            
            # Same domain is not external
            if parsed.netloc == site_parsed.netloc:
                return False
            
            return True
        except Exception:
            return False
    
    def _classify_dependency(self, url: str, tag_name: str) -> str:
        """Classify the type of dependency"""
        url_lower = url.lower()
        
        # Fonts
        if 'fonts.googleapis.com' in url_lower or url_lower.endswith(('.woff', '.woff2', '.ttf', '.otf')):
            return 'font'
        
        # CDN libraries
        cdn_domains = ['cdnjs.cloudflare.com', 'jsdelivr.net', 'unpkg.com', 'stackpath.bootstrapcdn.com']
        if any(domain in url_lower for domain in cdn_domains):
            return 'cdn'
        
        # APIs
        if 'api.' in url_lower or '/api/' in url_lower:
            return 'api'
        
        # Images
        if url_lower.endswith(('.jpg', '.jpeg', '.png', '.gif', '.svg', '.webp')):
            return 'image'
        
        # Widgets/iframes
        if tag_name in ['iframe', 'embed', 'object']:
            return 'widget'
        
        # Default to CDN for external resources
        return 'cdn'
    
    def _get_severity(self, dep_type: str, url: str) -> str:
        """Get severity level for dependency"""
        if dep_type == 'tracker':
            return 'critical'
        elif dep_type == 'api':
            return 'critical'
        elif dep_type == 'font':
            return 'warning'
        elif dep_type == 'cdn':
            return 'warning'
        else:
            return 'info'
    
    def _is_localizable(self, url: str, dep_type: str) -> bool:
        """Check if dependency can be localized"""
        return dep_type in ['font', 'cdn', 'image']
    
    def analyze_site(self) -> List[ExternalDependency]:
        """Analyze entire site for external dependencies"""
        logging.info(f"Analyzing site in {self.config.root_dir}")
        
        all_dependencies = []
        
        # Find all relevant files
        file_patterns = ['*.html', '*.htm', '*.css', '*.js']
        if self.config.deep_scan:
            file_patterns.extend(['*.json', '*.xml', '*.svg'])
        
        for pattern in file_patterns:
            for file_path in self.config.root_dir.rglob(pattern):
                if file_path.is_file():
                    dependencies = self.analyze_file(file_path)
                    all_dependencies.extend(dependencies)
        
        # Remove duplicates
        seen_urls = set()
        unique_dependencies = []
        for dep in all_dependencies:
            if dep.url not in seen_urls:
                seen_urls.add(dep.url)
                unique_dependencies.append(dep)
        
        self.dependencies = unique_dependencies
        return unique_dependencies

class OfflinePatcher:
    """Handles patching files to make them work offline"""
    
    def __init__(self, config: OfflineConfig, analyzer: DependencyAnalyzer):
        self.config = config
        self.analyzer = analyzer
        self.changes_made = {
            'absolute_urls': [],
            'tracking_removed': [],
            'fonts_localized': [],
            'cdn_localized': [],
            'comments_removed': [],
            'dead_links_removed': []
        }
    
    def patch_site(self) -> Dict[str, List[str]]:
        """Apply all patches to make site offline"""
        logging.info(f"Patching site in {self.config.root_dir}")
        
        # Find all HTML files
        html_files = list(self.config.root_dir.rglob('*.html')) + list(self.config.root_dir.rglob('*.htm'))
        logging.info(f"Found {len(html_files)} HTML files to patch")
        
        for html_file in html_files:
            logging.info(f"Patching {html_file.relative_to(self.config.root_dir)}")
            self._patch_html_file(html_file)
        
        # Patch CSS files
        css_files = list(self.config.root_dir.rglob('*.css'))
        for css_file in css_files:
            self._patch_css_file(css_file)
        
        # Patch JS files
        js_files = list(self.config.root_dir.rglob('*.js'))
        for js_file in js_files:
            self._patch_js_file(js_file)
        
        return self.changes_made
    
    def _patch_html_file(self, file_path: Path):
        """Patch a single HTML file"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            # Verificar se o conteúdo não está vazio
            if not content or not content.strip():
                logging.warning(f"Arquivo vazio ou inválido: {file_path}")
                return
            
            soup = BeautifulSoup(content, 'html.parser')
            
            # Verificar se o soup foi criado corretamente
            if soup is None:
                logging.warning(f"Não foi possível criar BeautifulSoup para: {file_path}")
                return
                
            modified = False
            
            # Convert absolute URLs
            if self._convert_absolute_urls(soup, file_path):
                modified = True
            
            # Remove tracking
            if self.config.remove_tracking and self._remove_tracking(soup, file_path):
                modified = True
            
            # Handle fonts
            if self.config.download_fonts and self._localize_fonts(soup, file_path):
                modified = True
            
            # Handle CDN libraries
            if self.config.download_cdn_libs and self._localize_cdn(soup, file_path):
                modified = True
            
            # Remove comments
            if self.config.remove_comments and self._remove_comments(soup, file_path):
                modified = True
            
            # Remove dead links
            if self.config.remove_dead_links and self._remove_dead_links(soup, file_path):
                modified = True
            
            # Save changes if in apply mode
            if self.config.apply and modified:
                try:
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(str(soup))
                    logging.info(f"Arquivo patched com sucesso: {file_path}")
                except Exception as write_error:
                    logging.error(f"Erro ao salvar arquivo {file_path}: {write_error}")
                    
        except Exception as e:
            logging.error(f"Error patching {file_path}: {e}")
            # Log adicional para debug
            logging.debug(f"Tipo de erro: {type(e).__name__}")
            logging.debug(f"Detalhes do erro: {str(e)}")
    
    def _convert_absolute_urls(self, soup: BeautifulSoup, file_path: Path) -> bool:
        """Convert absolute URLs to relative ones"""
        modified = False
        base_domain = urlparse(self.config.site_base).netloc
        
        for tag in soup.find_all(['a', 'img', 'script', 'link', 'iframe']):
            for attr in ['src', 'href']:
                if (url := tag.get(attr)):
                    url_str = str(url)
                    parsed = urlparse(url_str)
                    if parsed.netloc == base_domain:
                        # Convert to relative
                        relative = parsed.path
                        if parsed.query:
                            relative += f"?{parsed.query}"
                        tag[attr] = relative
                        self.changes_made['absolute_urls'].append(
                            f"{url_str} -> {relative}"
                        )
                        modified = True
        
        return modified
    
    def _remove_tracking(self, soup: BeautifulSoup, file_path: Path) -> bool:
        """Remove tracking scripts and pixels"""
        modified = False
        
        for pattern in TRACKING_PATTERNS:
            cre = re.compile(pattern, re.DOTALL)
            
            # Remove script tags
            for script in soup.find_all('script'):
                src = script.get('src')
                if src and cre.search(str(src)):
                    self.changes_made['tracking_removed'].append(str(src))
                    script.decompose()
                    modified = True
                    continue
                
                # Remove inline scripts
                text = script.string
                if text and cre.search(str(text)):
                    snippet = str(text)[:50]
                    self.changes_made['tracking_removed'].append(f"Inline: {snippet}...")
                    script.decompose()
                    modified = True
                    continue
        
        return modified
    
    def _localize_fonts(self, soup: BeautifulSoup, file_path: Path) -> bool:
        """Download and localize Google Fonts"""
        modified = False
        fonts_dir = self.config.root_dir / 'fonts'
        
        for link in soup.find_all('link'):
            href = link.get('href')
            if not href or not re.match(r'https?://fonts\.googleapis\.com/css', str(href)):
                continue
            
            try:
                # Download font CSS
                response = requests.get(str(href), timeout=30)
                if not response.ok:
                    continue
                
                # Parse and download individual fonts
                css_content = response.text
                font_urls = re.findall(r'url\(([^)]+)\)', css_content)
                
                for font_url in font_urls:
                    try:
                        font_response = requests.get(font_url, timeout=30)
                        if font_response.ok:
                            font_name = os.path.basename(urlparse(font_url).path)
                            font_path = fonts_dir / font_name
                            fonts_dir.mkdir(exist_ok=True)
                            
                            with open(font_path, 'wb') as f:
                                f.write(font_response.content)
                            
                            # Update CSS
                            css_content = css_content.replace(font_url, f'/fonts/{font_name}')
                    except Exception as e:
                        logging.warning(f"Failed to download font {font_url}: {e}")
                
                # Save modified CSS locally
                css_name = f"fonts_{hashlib.md5(str(href).encode()).hexdigest()[:8]}.css"
                css_path = self.config.root_dir / 'css' / css_name
                css_path.parent.mkdir(exist_ok=True)
                
                with open(css_path, 'w', encoding='utf-8') as f:
                    f.write(css_content)
                
                # Update link
                link['href'] = f'/css/{css_name}'
                self.changes_made['fonts_localized'].append(f"/css/{css_name}")
                modified = True
                
            except Exception as e:
                logging.error(f"Error localizing fonts in {file_path}: {e}")
        
        return modified
    
    def _localize_cdn(self, soup: BeautifulSoup, file_path: Path) -> bool:
        """Download and localize CDN libraries"""
        modified = False
        
        for lib_name, lib_info in CDN_LIBRARIES.items():
            lib_dir = self.config.root_dir / lib_info['local_dir']
            lib_dir.mkdir(parents=True, exist_ok=True)
            
            for pattern in lib_info['patterns']:
                cre = re.compile(pattern)
                
                for tag in soup.find_all(['script', 'link']):
                    url = tag.get('src') or tag.get('href')
                    if not url or not cre.search(str(url)):
                        continue
                    
                    try:
                        # Download resource
                        response = requests.get(str(url), timeout=30)
                        if not response.ok:
                            continue
                        
                        # Save locally
                        filename = os.path.basename(urlparse(str(url)).path)
                        if not filename:
                            filename = f"{lib_name}.min.js" if tag.name == 'script' else f"{lib_name}.min.css"
                        
                        local_path = lib_dir / filename
                        
                        with open(local_path, 'wb') as f:
                            f.write(response.content)
                        
                        # Update reference
                        attr = 'src' if tag.name == 'script' else 'href'
                        tag[attr] = f'/{lib_info["local_dir"]}/{filename}'
                        
                        self.changes_made['cdn_localized'].append(
                            f"{url} -> {local_path}"
                        )
                        modified = True
                        
                    except Exception as e:
                        logging.error(f"Error localizing {lib_name} in {file_path}: {e}")
        
        return modified
    
    def _remove_comments(self, soup: BeautifulSoup, file_path: Path) -> bool:
        """Remove HTML comments"""
        modified = False
        
        comments = soup.find_all(string=lambda text: isinstance(text, str) and text.strip().startswith('<!--'))
        for comment in comments:
            if comment.strip():
                self.changes_made['comments_removed'].append(comment.strip()[:50])
                comment.extract()
                modified = True
        
        return modified
    
    def _remove_dead_links(self, soup: BeautifulSoup, file_path: Path) -> bool:
        """Remove links to non-existent local files"""
        modified = False
        
        for tag in soup.find_all(['a', 'img', 'script', 'link']):
            for attr in ['src', 'href']:
                if (url := tag.get(attr)):
                    url_str = str(url)
                    if not url_str.startswith(('http', '//', '#')):
                        # Check if local file exists
                        rel_path = url_str.lstrip('/')
                        if rel_path not in self.analyzer.local_files:
                            logging.info(f"Removing dead link: {url_str} in {file_path}")
                            self.changes_made['dead_links_removed'].append(url_str)
                            tag.decompose()
                            modified = True
        
        return modified
    
    def _patch_css_file(self, file_path: Path):
        """Patch CSS file for offline use"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            modified = False
            
            # Convert absolute URLs in CSS
            base_domain = urlparse(self.config.site_base).netloc
            pattern = r'url\(["\']?(https?://' + re.escape(base_domain) + r'/[^"\']+)["\']?\)'
            
            def repl(m):
                inner = str(m.group(1))
                return f'url({urlparse(inner).path})'
            
            new_content = re.sub(pattern, repl, content)
            if new_content != content:
                modified = True
            
            # Remove comments if requested
            if self.config.remove_comments:
                new_content = re.sub(r'/\*.*?\*/', '', new_content, flags=re.DOTALL)
                if new_content != content:
                    modified = True
            
            if self.config.apply and modified:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(new_content)
                    
        except Exception as e:
            logging.error(f"Error patching CSS {file_path}: {e}")
    
    def _patch_js_file(self, file_path: Path):
        """Patch JavaScript file for offline use"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            modified = False
            
            # Convert absolute URLs in JS
            base_domain = urlparse(self.config.site_base).netloc
            pattern = r'["\']https?://' + re.escape(base_domain) + r'/[^"\']+["\']'
            
            def repl(m):
                inner = str(m.group(0))[1:-1]  # Remove quotes
                return f'"{urlparse(inner).path}"'
            
            new_content = re.sub(pattern, repl, content)
            if new_content != content:
                modified = True
            
            # Remove comments if requested
            if self.config.remove_comments:
                new_content = re.sub(r'//.*?\n|/\*.*?\*/', '', new_content, flags=re.DOTALL)
                if new_content != content:
                    modified = True
            
            if self.config.apply and modified:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(new_content)
                    
        except Exception as e:
            logging.error(f"Error patching JS {file_path}: {e}")

class OfflineVerifier:
    """Verifies that patches were applied correctly"""
    
    def __init__(self, config: OfflineConfig):
        self.config = config
    
    def verify_patches(self) -> Dict[str, List[str]]:
        """Verify that patches were applied and site is offline"""
        logging.info("Verifying offline patches...")
        
        verification_results = {
            'remaining_external': [],
            'broken_links': [],
            'missing_files': [],
            'verification_passed': True
        }
        
        # Re-analyze site for remaining external dependencies
        analyzer = DependencyAnalyzer(self.config)
        dependencies = analyzer.analyze_site()
        
        for dep in dependencies:
            if dep.severity == 'critical':
                verification_results['remaining_external'].append(f"{dep.url} in {dep.location}")
                verification_results['verification_passed'] = False
        
        return verification_results

def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('--root', type=Path, required=True,
                       help='Root directory of downloaded site')
    parser.add_argument('--site-base', required=True,
                       help='Original site URL for rewriting absolute paths')
    parser.add_argument('--apply', action='store_true',
                       help='Apply changes (default is dry-run)')
    parser.add_argument('--remove-tracking', action='store_true',
                       help='Remove common analytics/tracking scripts')
    parser.add_argument('--report', type=Path, default='offline_report.json',
                       help='Output analysis report')
    parser.add_argument('--download-fonts', action='store_true',
                       help='Try to download and localize Google Fonts')
    parser.add_argument('--download-cdn-libs', action='store_true',
                       help='Try to download common CDN libraries')
    parser.add_argument('--remove-comments', action='store_true',
                       help='Remove HTML/CSS/JS comments')
    parser.add_argument('--remove-dead-links', action='store_true',
                       help='Remove links to non-existent local files')
    parser.add_argument('--verify-patch', action='store_true',
                       help='Run verification after patching')
    parser.add_argument('--deep-scan', action='store_true',
                       help='Perform deep scan of all file types')
    
    args = parser.parse_args()
    
    # Create configuration
    config = OfflineConfig(
        root_dir=args.root,
        site_base=args.site_base,
        apply=args.apply,
        remove_tracking=args.remove_tracking,
        download_fonts=args.download_fonts,
        download_cdn_libs=args.download_cdn_libs,
        remove_comments=args.remove_comments,
        remove_dead_links=args.remove_dead_links,
        verify_patch=args.verify_patch,
        deep_scan=args.deep_scan,
        report_file=args.report
    )
    
    # Analyze dependencies
    analyzer = DependencyAnalyzer(config)
    dependencies = analyzer.analyze_site()
    
    # Generate detailed report
    report = {
        'timestamp': datetime.now().isoformat(),
        'site_base': config.site_base,
        'root_dir': str(config.root_dir),
        'apply_mode': config.apply,
        'total_dependencies': len(dependencies),
        'dependencies_by_type': {},
        'dependencies_by_severity': {},
        'dependencies': []
    }
    
    # Categorize dependencies
    for dep in dependencies:
        dep_dict = {
            'url': dep.url,
            'type': dep.type,
            'location': dep.location,
            'context': dep.context,
            'severity': dep.severity,
            'localizable': dep.localizable
        }
        report['dependencies'].append(dep_dict)
        
        # Count by type
        if dep.type not in report['dependencies_by_type']:
            report['dependencies_by_type'][dep.type] = 0
        report['dependencies_by_type'][dep.type] += 1
        
        # Count by severity
        if dep.severity not in report['dependencies_by_severity']:
            report['dependencies_by_severity'][dep.severity] = 0
        report['dependencies_by_severity'][dep.severity] += 1
    
    # Apply patches if requested
    if config.apply:
        patcher = OfflinePatcher(config, analyzer)
        changes = patcher.patch_site()
        report['changes_applied'] = changes
        
        # Verify patches if requested
        if config.verify_patch:
            verifier = OfflineVerifier(config)
            verification = verifier.verify_patches()
            report['verification'] = verification
    
    # Save report
    with open(config.report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    
    # Print summary
    print(f"\nReport saved to {config.report_file}")
    print("\nSummary:")
    print(f"- Total external dependencies found: {len(dependencies)}")
    print(f"- Critical dependencies: {report['dependencies_by_severity'].get('critical', 0)}")
    print(f"- Warning dependencies: {report['dependencies_by_severity'].get('warning', 0)}")
    print(f"- Info dependencies: {report['dependencies_by_severity'].get('info', 0)}")
    
    if config.apply:
        print(f"- Changes applied: {sum(len(v) for v in changes.values())}")
        if config.verify_patch:
            print(f"- Verification passed: {report.get('verification', {}).get('verification_passed', False)}")

if __name__ == '__main__':
    main()
