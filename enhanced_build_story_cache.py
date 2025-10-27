#!/usr/bin/env python3
"""
enhanced_build_story_cache.py - Enhanced flexible data extraction tool

This is an enhanced version of build_story_cache.py with improved configurability
and robustness for extracting dynamic data from downloaded sites.

Key Features:
- Configurable payload variable names (--payload-var)
- Configurable story/item key names (--story-key)
- Configurable output directory (--cache-dir)
- Enhanced JSON parsing with multiple fallback strategies
- Improved Playwright fallback with better error handling
- Support for multiple data formats and structures
- Detailed extraction reporting

Usage:
    python enhanced_build_story_cache.py [options] --root DOWNLOADED_SITE_DIR

Options:
    --root DIR              Root directory of downloaded site
    --out DIR              Output cache directory (default: <root>/api_cache)
    --payload-var VAR      Global variable to extract (default: window.__NUXT__)
    --story-key KEY        Key that identifies items to save (default: full_slug)
    --cache-dir DIR        Cache directory name (default: api_cache)
    --fallback-playwright   Use Playwright as fallback when static extraction fails
    --deep-extraction      Perform deep extraction of nested objects
    --extract-all          Extract all objects, not just those with story-key
    --format FORMAT        Output format: json, yaml, csv (default: json)
    --report FILE          Generate extraction report (default: extraction_report.json)
"""

import os
import sys
import json
import re
import argparse
import threading
import http.server
import socketserver
import asyncio
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from urllib.parse import quote, urlparse
from dataclasses import dataclass, field
import hashlib
from datetime import datetime

try:
    from playwright.async_api import async_playwright
except ImportError:
    async_playwright = None

try:
    import yaml
except ImportError:
    yaml = None

try:
    import csv
except ImportError:
    csv = None

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

@dataclass
class ExtractionConfig:
    """Configuration for data extraction"""
    root_dir: Path
    output_dir: Optional[Path] = None
    payload_var: str = "window.__NUXT__"
    story_key: str = "full_slug"
    cache_dir: str = "api_cache"
    fallback_playwright: bool = True
    deep_extraction: bool = False
    extract_all: bool = False
    output_format: str = "json"
    report_file: Path = Path("extraction_report.json")
    
    def __post_init__(self):
        self.root_dir = Path(self.root_dir)
        if self.output_dir is None:
            self.output_dir = self.root_dir / self.cache_dir
        else:
            self.output_dir = Path(self.output_dir)
        self.report_file = Path(self.report_file)

@dataclass
class ExtractionResult:
    """Result of data extraction"""
    success: bool
    extracted_count: int
    files_scanned: int
    payloads_found: int
    errors: List[str] = field(default_factory=list)
    extracted_items: List[Dict[str, Any]] = field(default_factory=list)

class JSONParser:
    """Enhanced JSON parser with multiple fallback strategies"""
    
    @staticmethod
    def parse_with_fallbacks(text: str) -> Optional[Dict]:
        """Try multiple parsing strategies"""
        strategies = [
            JSONParser._parse_direct,
            JSONParser._parse_with_unicode_fix,
            JSONParser._parse_with_trailing_comma_fix,
            JSONParser._parse_with_unquoted_keys,
            JSONParser._parse_with_single_quotes,
            JSONParser._parse_with_comments_removed,
            JSONParser._parse_with_multiple_fixes
        ]
        
        for strategy in strategies:
            try:
                result = strategy(text)
                if result is not None:
                    return result
            except Exception:
                continue
        
        return None
    
    @staticmethod
    def _parse_direct(text: str) -> Optional[Dict]:
        """Direct JSON parsing"""
        return json.loads(text)
    
    @staticmethod
    def _parse_with_unicode_fix(text: str) -> Optional[Dict]:
        """Fix common unicode escapes"""
        fixed = text.replace('\\u002F', '/')
        return json.loads(fixed)
    
    @staticmethod
    def _parse_with_trailing_comma_fix(text: str) -> Optional[Dict]:
        """Remove trailing commas"""
        fixed = re.sub(r',\s*([}\]])', r'\1', text)
        return json.loads(fixed)
    
    @staticmethod
    def _parse_with_unquoted_keys(text: str) -> Optional[Dict]:
        """Quote unquoted keys"""
        fixed = re.sub(r'([{,\s])(\s*)([A-Za-z0-9_\-@]+)\s*:', r'\1"\3":', text)
        return json.loads(fixed)
    
    @staticmethod
    def _parse_with_single_quotes(text: str) -> Optional[Dict]:
        """Replace single quotes with double quotes"""
        def replace_quotes(s):
            return re.sub(r"'([^'\\]*(?:\\.[^'\\]*)*)'", 
                         lambda m: '"' + m.group(1).replace('"', '\\"') + '"', s)
        
        fixed = replace_quotes(text)
        return json.loads(fixed)
    
    @staticmethod
    def _parse_with_comments_removed(text: str) -> Optional[Dict]:
        """Remove JavaScript comments"""
        fixed = re.sub(r'//.*?\n|/\*.*?\*/', '', text, flags=re.DOTALL)
        return json.loads(fixed)
    
    @staticmethod
    def _parse_with_multiple_fixes(text: str) -> Optional[Dict]:
        """Apply multiple fixes in sequence"""
        fixed = text
        
        # Fix unicode
        fixed = fixed.replace('\\u002F', '/')
        
        # Remove trailing commas
        fixed = re.sub(r',\s*([}\]])', r'\1', fixed)
        
        # Quote unquoted keys
        fixed = re.sub(r'([{,\s])(\s*)([A-Za-z0-9_\-@]+)\s*:', r'\1"\3":', fixed)
        
        # Replace single quotes
        fixed = re.sub(r"'([^'\\]*(?:\\.[^'\\]*)*)'", 
                      lambda m: '"' + m.group(1).replace('"', '\\"') + '"', fixed)
        
        # Remove comments
        fixed = re.sub(r'//.*?\n|/\*.*?\*/', '', fixed, flags=re.DOTALL)
        
        return json.loads(fixed)

class DataExtractor:
    """Enhanced data extractor with configurable options"""
    
    def __init__(self, config: ExtractionConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.extraction_stats = {
            'files_scanned': 0,
            'payloads_found': 0,
            'payloads_parsed': 0,
            'items_extracted': 0,
            'errors': []
        }
    
    def extract_from_site(self) -> ExtractionResult:
        """Extract data from entire site"""
        self.logger.info(f"Extracting data from {self.config.root_dir}")
        
        # Ensure output directory exists
        self.config.output_dir.mkdir(parents=True, exist_ok=True)
        
        # First try static extraction
        static_result = self._static_extraction()
        
        # If static extraction found nothing and Playwright is available, try dynamic extraction
        if (static_result.extracted_count == 0 and 
            self.config.fallback_playwright and 
            async_playwright is not None):
            
            self.logger.info("Static extraction found no data, trying Playwright fallback...")
            dynamic_result = self._dynamic_extraction()
            
            # Merge results
            static_result.extracted_count += dynamic_result.extracted_count
            static_result.extracted_items.extend(dynamic_result.extracted_items)
            static_result.errors.extend(dynamic_result.errors)
        
        return static_result
    
    def _static_extraction(self) -> ExtractionResult:
        """Perform static extraction from files"""
        result = ExtractionResult(success=False, extracted_count=0, files_scanned=0, payloads_found=0)
        
        # Find all relevant files
        file_patterns = ['*.html', '*.htm', '*.js', '*.json']
        for pattern in file_patterns:
            for file_path in self.config.root_dir.rglob(pattern):
                if file_path.is_file():
                    result.files_scanned += 1
                    self.extraction_stats['files_scanned'] += 1
                    
                    try:
                        file_result = self._extract_from_file(file_path)
                        result.payloads_found += file_result['payloads_found']
                        result.extracted_count += file_result['extracted_count']
                        result.extracted_items.extend(file_result['extracted_items'])
                    except Exception as e:
                        error_msg = f"Error processing {file_path}: {e}"
                        result.errors.append(error_msg)
                        self.extraction_stats['errors'].append(error_msg)
                        self.logger.warning(error_msg)
        
        result.success = result.extracted_count > 0
        return result
    
    def _extract_from_file(self, file_path: Path) -> Dict[str, Any]:
        """Extract data from a single file"""
        result = {
            'payloads_found': 0,
            'extracted_count': 0,
            'extracted_items': []
        }
        
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
        except Exception as e:
            raise Exception(f"Could not read file: {e}")
        
        # Extract payloads using multiple strategies
        payloads = self._find_payloads(content)
        result['payloads_found'] = len(payloads)
        self.extraction_stats['payloads_found'] += len(payloads)
        
        for payload_text in payloads:
            try:
                parsed = JSONParser.parse_with_fallbacks(payload_text)
                if parsed is not None:
                    self.extraction_stats['payloads_parsed'] += 1
                    
                    # Extract items from parsed data
                    items = self._extract_items_from_object(parsed)
                    result['extracted_count'] += len(items)
                    result['extracted_items'].extend(items)
                    
            except Exception as e:
                error_msg = f"Failed to parse payload in {file_path}: {e}"
                result['errors'] = result.get('errors', [])
                result['errors'].append(error_msg)
                self.logger.warning(error_msg)
        
        return result
    
    def _find_payloads(self, content: str) -> List[str]:
        """Find payloads in content using multiple strategies"""
        payloads = []
        
        # Strategy 1: Script tag with specific ID
        id_pattern = rf'<script[^>]+id=["\']?{re.escape(self.config.payload_var.replace("window.", ""))}["\'][^>]*>([\s\S]*?)</script>'
        for match in re.finditer(id_pattern, content, re.IGNORECASE):
            inner = match.group(1).strip()
            if inner:
                payloads.append(inner)
        
        # Strategy 2: Explicit assignment
        assignment_pattern = rf'(?:window\.)?{re.escape(self.config.payload_var.replace("window.", ""))}\s*=\s*\{{'
        for match in re.finditer(assignment_pattern, content):
            brace_pos = match.end() - 1
            obj_text = self._extract_balanced_braces(content, brace_pos)
            if obj_text:
                payloads.append(obj_text)
        
        # Strategy 3: Look for story key occurrences
        if self.config.story_key:
            key_pattern = rf'"{re.escape(self.config.story_key)}"'
            for match in re.finditer(key_pattern, content):
                start = content.rfind('{', 0, match.start())
                if start != -1:
                    obj_text = self._extract_balanced_braces(content, start)
                    if obj_text:
                        payloads.append(obj_text)
        
        # Strategy 4: Look for JSON-like objects
        json_pattern = r'\{(?:[^{}]|{[^{}]*})*\}'
        for match in re.finditer(json_pattern, content):
            potential_json = match.group(0)
            if len(potential_json) > 100:  # Only consider substantial objects
                payloads.append(potential_json)
        
        # Remove duplicates
        seen = set()
        unique_payloads = []
        for payload in payloads:
            if payload not in seen:
                seen.add(payload)
                unique_payloads.append(payload)
        
        return unique_payloads
    
    def _extract_balanced_braces(self, text: str, start_idx: int) -> Optional[str]:
        """Extract balanced braces starting from start_idx"""
        i = start_idx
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
                        return text[start_idx:i+1]
            i += 1
        
        return None
    
    def _extract_items_from_object(self, obj: Any) -> List[Dict[str, Any]]:
        """Extract items from parsed object"""
        items = []
        
        if isinstance(obj, dict):
            # Check if this object itself is an item
            if self._is_item(obj):
                items.append(obj)
            
            # Recursively search for items
            for value in obj.values():
                items.extend(self._extract_items_from_object(value))
        
        elif isinstance(obj, list):
            for item in obj:
                items.extend(self._extract_items_from_object(item))
        
        return items
    
    def _is_item(self, obj: Dict[str, Any]) -> bool:
        """Check if object is an item to extract"""
        if not isinstance(obj, dict):
            return False
        
        # If extract_all is True, extract all objects
        if self.config.extract_all:
            return True
        
        # Check for story key
        if self.config.story_key in obj:
            return True
        
        # Check for common item patterns
        item_indicators = ['id', 'slug', 'title', 'name', 'url', 'path']
        return any(key in obj for key in item_indicators)
    
    def _dynamic_extraction(self) -> ExtractionResult:
        """Perform dynamic extraction using Playwright"""
        result = ExtractionResult(success=False, extracted_count=0, files_scanned=0, payloads_found=0)
        
        if async_playwright is None:
            result.errors.append("Playwright not available for dynamic extraction")
            return result
        
        try:
            # Find HTML files to process
            html_files = []
            for pattern in ['*.html', '*.htm']:
                html_files.extend(self.config.root_dir.rglob(pattern))
            
            if not html_files:
                result.errors.append("No HTML files found for dynamic extraction")
                return result
            
            # Start temporary server
            server_result = self._start_temp_server()
            if not server_result['success']:
                result.errors.append(f"Failed to start temporary server: {server_result['error']}")
                return result
            
            port = server_result['port']
            
            try:
                # Run Playwright extraction
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                extracted_items = loop.run_until_complete(
                    self._run_playwright_extraction(html_files, port)
                )
                loop.close()
                
                result.extracted_count = len(extracted_items)
                result.extracted_items = extracted_items
                result.success = len(extracted_items) > 0
                
            finally:
                server_result['server'].shutdown()
                os.chdir(server_result['original_dir'])
        
        except Exception as e:
            result.errors.append(f"Dynamic extraction failed: {e}")
            self.logger.error(f"Dynamic extraction error: {e}")
        
        return result
    
    def _start_temp_server(self) -> Dict[str, Any]:
        """Start temporary HTTP server for Playwright"""
        try:
            class QuietHandler(http.server.SimpleHTTPRequestHandler):
                def log_message(self, format, *args):
                    pass
            
            server = socketserver.TCPServer(('127.0.0.1', 0), QuietHandler)
            port = server.server_address[1]
            
            # Change to root directory
            original_dir = os.getcwd()
            os.chdir(self.config.root_dir)
            
            # Start server in background
            server_thread = threading.Thread(target=server.serve_forever, daemon=True)
            server_thread.start()
            
            return {
                'success': True,
                'server': server,
                'port': port,
                'original_dir': original_dir
            }
        
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    async def _run_playwright_extraction(self, html_files: List[Path], port: int) -> List[Dict[str, Any]]:
        """Run Playwright extraction on HTML files"""
        extracted_items = []
        
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()
            
            for html_file in html_files:
                try:
                    rel_path = html_file.relative_to(self.config.root_dir)
                    url = f'http://127.0.0.1:{port}/{rel_path}'
                    
                    await page.goto(url, wait_until='networkidle', timeout=30000)
                    
                    # Extract payload variable
                    payload_var = self.config.payload_var.replace('window.', '')
                    eval_script = f'() => (window.{payload_var} ? window.{payload_var} : null)'
                    
                    payload_data = await page.evaluate(eval_script)
                    
                    if payload_data:
                        # Extract items from payload
                        items = self._extract_items_from_object(payload_data)
                        extracted_items.extend(items)
                        
                        self.logger.info(f"Extracted {len(items)} items from {rel_path}")
                
                except Exception as e:
                    self.logger.warning(f"Failed to extract from {html_file}: {e}")
            
            await browser.close()
        
        return extracted_items
    
    def save_extracted_data(self, items: List[Dict[str, Any]]) -> Dict[str, str]:
        """Save extracted data to files"""
        saved_files = {}
        
        for item in items:
            try:
                # Generate filename based on item content
                filename = self._generate_filename(item)
                file_path = self.config.output_dir / filename
                
                # Save in requested format
                if self.config.output_format == 'json':
                    with open(file_path, 'w', encoding='utf-8') as f:
                        json.dump({'item': item}, f, ensure_ascii=False, indent=2)
                
                elif self.config.output_format == 'yaml' and yaml:
                    with open(file_path, 'w', encoding='utf-8') as f:
                        yaml.dump({'item': item}, f, default_flow_style=False, allow_unicode=True)
                
                elif self.config.output_format == 'csv' and csv:
                    self._save_as_csv(item, file_path)
                
                saved_files[filename] = str(file_path)
                
            except Exception as e:
                self.logger.error(f"Failed to save item: {e}")
        
        # Create index file
        self._create_index_file(saved_files)
        
        return saved_files
    
    def _generate_filename(self, item: Dict[str, Any]) -> str:
        """Generate filename for item"""
        # Try to use story key value
        if self.config.story_key in item:
            key_value = str(item[self.config.story_key])
            safe_key = quote(key_value, safe='')
            return f"{safe_key}.{self.config.output_format}"
        
        # Fallback to other identifiers
        for key in ['id', 'slug', 'title', 'name', 'url']:
            if key in item:
                key_value = str(item[key])
                safe_key = quote(key_value, safe='')
                return f"{safe_key}.{self.config.output_format}"
        
        # Generate hash-based filename
        item_str = json.dumps(item, sort_keys=True)
        item_hash = hashlib.md5(item_str.encode()).hexdigest()[:8]
        return f"item_{item_hash}.{self.config.output_format}"
    
    def _save_as_csv(self, item: Dict[str, Any], file_path: Path):
        """Save item as CSV"""
        flattened = self._flatten_dict(item)
        
        with open(file_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['key', 'value'])
            for key, value in flattened.items():
                writer.writerow([key, str(value)])
    
    def _flatten_dict(self, d: Dict[str, Any], parent_key: str = '', sep: str = '.') -> Dict[str, Any]:
        """Flatten nested dictionary"""
        items = []
        for k, v in d.items():
            new_key = f"{parent_key}{sep}{k}" if parent_key else k
            if isinstance(v, dict):
                items.extend(self._flatten_dict(v, new_key, sep=sep).items())
            else:
                items.append((new_key, v))
        return dict(items)
    
    def _create_index_file(self, saved_files: Dict[str, str]):
        """Create index file with all extracted items"""
        index_data = {
            'timestamp': datetime.now().isoformat(),
            'config': {
                'payload_var': self.config.payload_var,
                'story_key': self.config.story_key,
                'output_format': self.config.output_format
            },
            'stats': self.extraction_stats,
            'files': saved_files,
            'count': len(saved_files)
        }
        
        index_path = self.config.output_dir / 'index.json'
        with open(index_path, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False)

def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('--root', required=True, type=Path,
                       help='Root directory of downloaded site')
    parser.add_argument('--out', type=Path,
                       help='Output cache directory (default: <root>/api_cache)')
    parser.add_argument('--payload-var', default='window.__NUXT__',
                       help='Global variable to extract (default: window.__NUXT__)')
    parser.add_argument('--story-key', default='full_slug',
                       help='Key that identifies items to save (default: full_slug)')
    parser.add_argument('--cache-dir', default='api_cache',
                       help='Cache directory name (default: api_cache)')
    parser.add_argument('--fallback-playwright', action='store_true',
                       help='Use Playwright as fallback when static extraction fails')
    parser.add_argument('--deep-extraction', action='store_true',
                       help='Perform deep extraction of nested objects')
    parser.add_argument('--extract-all', action='store_true',
                       help='Extract all objects, not just those with story-key')
    parser.add_argument('--format', choices=['json', 'yaml', 'csv'], default='json',
                       help='Output format (default: json)')
    parser.add_argument('--report', type=Path, default='extraction_report.json',
                       help='Generate extraction report')
    
    args = parser.parse_args()
    
    # Validate arguments
    if not args.root.exists() or not args.root.is_dir():
        print(f"Error: Root directory not found: {args.root}")
        sys.exit(1)
    
    # Create configuration
    config = ExtractionConfig(
        root_dir=args.root,
        output_dir=args.out,
        payload_var=args.payload_var,
        story_key=args.story_key,
        cache_dir=args.cache_dir,
        fallback_playwright=args.fallback_playwright,
        deep_extraction=args.deep_extraction,
        extract_all=args.extract_all,
        output_format=args.format,
        report_file=args.report
    )
    
    # Run extraction
    extractor = DataExtractor(config)
    result = extractor.extract_from_site()
    
    # Save extracted data
    if result.extracted_items:
        saved_files = extractor.save_extracted_data(result.extracted_items)
        print(f"Extracted {len(result.extracted_items)} items to {config.output_dir}")
        print(f"Saved {len(saved_files)} files")
    else:
        print("No data extracted")
    
    # Generate report
    report_data = {
        'timestamp': datetime.now().isoformat(),
        'config': {
            'root_dir': str(config.root_dir),
            'output_dir': str(config.output_dir),
            'payload_var': config.payload_var,
            'story_key': config.story_key,
            'output_format': config.output_format
        },
        'result': {
            'success': result.success,
            'extracted_count': result.extracted_count,
            'files_scanned': result.files_scanned,
            'payloads_found': result.payloads_found,
            'errors': result.errors
        },
        'stats': extractor.extraction_stats
    }
    
    with open(config.report_file, 'w', encoding='utf-8') as f:
        json.dump(report_data, f, indent=2, ensure_ascii=False)
    
    print(f"Extraction report saved to {config.report_file}")
    
    if result.errors:
        print(f"\nErrors encountered: {len(result.errors)}")
        for error in result.errors[:5]:  # Show first 5 errors
            print(f"  - {error}")

if __name__ == '__main__':
    main()
