#!/usr/bin/env python3
"""
enhanced_url_normalizer.py - Normalizador de URLs baseado no retry_quickfix.py

Melhora a normalização de URLs com escape sequences e hosts embutidos,
combinando as melhores práticas dos scripts antigos.

Usage:
    python enhanced_url_normalizer.py --input failed_urls.json --output normalized_urls.json
"""

import json
import re
import logging
from pathlib import Path
from urllib.parse import urlparse, unquote
from typing import List, Dict, Set
import argparse

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class URLNormalizer:
    """Normaliza URLs com escape sequences e hosts embutidos"""
    
    def __init__(self):
        # Hosts conhecidos baseados no retry_quickfix.py
        self.known_hosts = [
            'a.storyblok.com',
            'cdn.jsdelivr.net', 
            'cdn.storyblok.com',
            'storyblok.com',
            'amazonaws.com',
            'cloudfront.net',
            'fonts.googleapis.com',
            'fonts.gstatic.com'
        ]
        
        # Padrões de escape sequences comuns
        self.escape_patterns = [
            (r'\\u002F', '/'),
            (r'\\/', '/'),
            (r'\\\\', '/'),
            (r'\\', '/'),
            (r'http:/', 'http://'),
            (r'https:/', 'https://'),
        ]
        
        # Estatísticas
        self.stats = {
            'total_processed': 0,
            'normalized': 0,
            'unchanged': 0,
            'failed': 0,
            'patterns_found': {}
        }
    
    def normalize_url(self, url: str) -> Dict[str, str]:
        """
        Normaliza uma URL e retorna informações sobre a normalização
        
        Returns:
            Dict com 'original', 'normalized', 'changed', 'pattern_used'
        """
        self.stats['total_processed'] += 1
        
        original = url
        normalized = url
        changed = False
        pattern_used = None
        
        try:
            # Aplica padrões de escape sequences
            for pattern, replacement in self.escape_patterns:
                if re.search(pattern, normalized):
                    normalized = re.sub(pattern, replacement, normalized)
                    changed = True
                    pattern_used = pattern
                    self.stats['patterns_found'][pattern] = self.stats['patterns_found'].get(pattern, 0) + 1
            
            # Procura por hosts conhecidos
            for host in self.known_hosts:
                idx = normalized.find(host)
                if idx != -1:
                    rest = normalized[idx + len(host):]
                    if not rest.startswith('/'):
                        rest = '/' + rest.lstrip('/\\')
                    normalized = 'https://' + host + rest
                    changed = True
                    pattern_used = f"host_embed_{host}"
                    break
            
            # Fallback: padrão /journal/host/ style
            if not changed:
                m = re.search(r'/journal/([a-z0-9.-]+)(/.*)', normalized)
                if m:
                    host = m.group(1)
                    rest = m.group(2)
                    normalized = 'https://' + host + rest
                    changed = True
                    pattern_used = "journal_pattern"
            
            # Limpa barras extras após protocolo
            if normalized.startswith('https:///'):
                normalized = normalized.replace('https:///', 'https://')
                changed = True
                if not pattern_used:
                    pattern_used = "protocol_cleanup"
            
            # Valida URL final
            try:
                parsed = urlparse(normalized)
                if not parsed.scheme or not parsed.netloc:
                    raise ValueError("Invalid URL structure")
            except Exception:
                # Se a normalização falhou, mantém a original
                normalized = original
                changed = False
                pattern_used = None
                self.stats['failed'] += 1
                logging.warning(f"Failed to normalize URL: {original}")
                return {
                    'original': original,
                    'normalized': original,
                    'changed': False,
                    'pattern_used': None,
                    'error': 'Invalid URL structure'
                }
            
            if changed:
                self.stats['normalized'] += 1
                logging.debug(f"Normalized: {original} -> {normalized}")
            else:
                self.stats['unchanged'] += 1
            
            return {
                'original': original,
                'normalized': normalized,
                'changed': changed,
                'pattern_used': pattern_used
            }
            
        except Exception as e:
            self.stats['failed'] += 1
            logging.error(f"Error normalizing URL {original}: {e}")
            return {
                'original': original,
                'normalized': original,
                'changed': False,
                'pattern_used': None,
                'error': str(e)
            }
    
    def normalize_batch(self, urls: List[str]) -> List[Dict[str, str]]:
        """Normaliza uma lista de URLs"""
        results = []
        
        for url in urls:
            result = self.normalize_url(url)
            results.append(result)
        
        return results
    
    def get_statistics(self) -> Dict:
        """Retorna estatísticas da normalização"""
        total = self.stats['total_processed']
        if total == 0:
            return self.stats
        
        self.stats['normalization_rate'] = (self.stats['normalized'] / total) * 100
        self.stats['success_rate'] = ((total - self.stats['failed']) / total) * 100
        
        return self.stats

def load_failed_urls(input_file: Path) -> List[str]:
    """Carrega URLs de diferentes formatos de arquivo"""
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        urls = []
        
        if isinstance(data, dict):
            # Formato recovery_summary.json
            if 'failed_urls' in data:
                urls = data['failed_urls']
            # Formato com entries
            elif 'entries' in data:
                urls = [entry.get('url') for entry in data['entries'] if entry.get('url')]
            # Formato com domains
            elif 'domains' in data:
                for domain_urls in data['domains'].values():
                    urls.extend([item.get('url') for item in domain_urls if item.get('url')])
        elif isinstance(data, list):
            # Lista direta de URLs ou objetos
            for item in data:
                if isinstance(item, str):
                    urls.append(item)
                elif isinstance(item, dict) and 'url' in item:
                    urls.append(item['url'])
        
        # Remove URLs duplicadas mantendo ordem
        seen = set()
        unique_urls = []
        for url in urls:
            if url and url not in seen:
                seen.add(url)
                unique_urls.append(url)
        
        return unique_urls
        
    except Exception as e:
        logging.error(f"Error loading failed URLs from {input_file}: {e}")
        return []

def main():
    parser = argparse.ArgumentParser(description="Normalize URLs with escape sequences and embedded hosts")
    parser.add_argument("--input", required=True, type=Path, help="Input JSON file with failed URLs")
    parser.add_argument("--output", required=True, type=Path, help="Output JSON file for normalized URLs")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Carrega URLs
    logging.info(f"Loading URLs from {args.input}")
    urls = load_failed_urls(args.input)
    
    if not urls:
        logging.error("No URLs found in input file")
        return
    
    logging.info(f"Found {len(urls)} URLs to normalize")
    
    # Normaliza URLs
    normalizer = URLNormalizer()
    results = normalizer.normalize_batch(urls)
    
    # Salva resultados
    output_data = {
        'timestamp': str(Path().cwd()),
        'input_file': str(args.input),
        'total_urls': len(urls),
        'statistics': normalizer.get_statistics(),
        'results': results
    }
    
    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)
    
    # Imprime estatísticas
    stats = normalizer.get_statistics()
    print("\n" + "="*60)
    print("URL NORMALIZATION STATISTICS")
    print("="*60)
    print(f"Total URLs processed: {stats['total_processed']}")
    print(f"Successfully normalized: {stats['normalized']}")
    print(f"Unchanged: {stats['unchanged']}")
    print(f"Failed: {stats['failed']}")
    print(f"Normalization rate: {stats['normalization_rate']:.1f}%")
    print(f"Success rate: {stats['success_rate']:.1f}%")
    
    if stats['patterns_found']:
        print("\nPatterns found:")
        for pattern, count in stats['patterns_found'].items():
            print(f"  {pattern}: {count}")
    
    print(f"\nResults saved to: {args.output}")
    print("="*60)

if __name__ == "__main__":
    main()
