#!/usr/bin/env python3
"""
downloader.py - Unified CLI for Super Robust Downloader System

This is a unified command-line interface that provides access to all
functionality of the Super Robust Downloader system through a single
entry point.

Usage:
    # Full download workflow
    python downloader.py run <url> [options]
    
    # Resume interrupted download
    python downloader.py resume <url> [options]
    
    # Run individual steps
    python downloader.py step download <url> [options]
    python downloader.py step normalize [options]
    python downloader.py step retry [options]
    python downloader.py step process [options]
    python downloader.py step extract [options]
    python downloader.py step serve [options]
    
    # List available steps
    python downloader.py list-steps
"""

import argparse
import subprocess
import sys
from pathlib import Path


class DownloaderCLI:
    """Unified CLI for the downloader system"""
    
    def __init__(self):
        self.script_dir = Path(__file__).parent
        
    def run_command(self, cmd, allow_failure=False):
        """Run a command and return success status"""
        try:
            result = subprocess.run(
                cmd,
                stdout=sys.stdout,
                stderr=sys.stderr,
                check=not allow_failure
            )
            return result.returncode == 0
        except Exception as e:
            print(f"Error running command: {e}")
            return False
    
    def list_steps(self):
        """List all available steps"""
        steps = {
            'download': 'Download site using enhanced_recover_site.py',
            'normalize': 'Normalize URLs using enhanced_url_normalizer.py',
            'retry': 'Retry failed downloads using enhanced_retry_system.py',
            'process': 'Process for offline use using enhanced_make_site_offline.py',
            'extract': 'Extract dynamic data using enhanced_build_story_cache.py',
            'serve': 'Start local server using local_server_offline.py'
        }
        
        print("\n" + "="*60)
        print("AVAILABLE STEPS")
        print("="*60)
        for step, description in steps.items():
            print(f"  {step:15} - {description}")
        print("="*60)
    
    def run_full(self, url, out_dir='downloaded_site', **options):
        """Run full download workflow"""
        print(f"\n🚀 Starting full download workflow for {url}")
        print("="*80)
        
        script = self.script_dir / 'super_robust_downloader.py'
        cmd = [sys.executable, str(script), '--url', url, '--out-dir', out_dir]
        
        if options.get('resume'):
            cmd.append('--resume')
        
        return self.run_command(cmd)
    
    def run_resume(self, url, out_dir='downloaded_site', **options):
        """Resume interrupted download"""
        print(f"\n🔄 Resuming download for {url}")
        print("="*80)
        
        script = self.script_dir / 'super_robust_downloader.py'
        cmd = [sys.executable, str(script), '--url', url, '--out-dir', out_dir, '--resume']
        
        return self.run_command(cmd)
    
    def run_step(self, step_name, url=None, out_dir='downloaded_site', **options):
        """Run an individual step"""
        step_map = {
            'download': {
                'script': 'enhanced_recover_site.py',
                'args': [url] if url else [],
                'required_args': ['out-dir', 'max-depth', 'timeout', 'workers'],
                'flags': ['anti-detection', 'random-delays', 'capture-iframes', 'capture-service-workers']
            },
            'normalize': {
                'script': 'enhanced_url_normalizer.py',
                'args': [],
                'required_args': ['input', 'output'],
                'flags': []
            },
            'retry': {
                'script': 'enhanced_retry_system.py',
                'args': [],
                'required_args': ['input', 'out-dir'],
                'flags': ['max-concurrent']
            },
            'process': {
                'script': 'enhanced_make_site_offline.py',
                'args': [],
                'required_args': ['root', 'site-base'],
                'flags': ['apply', 'remove-tracking', 'download-fonts', 'download-cdn-libs', 
                          'remove-dead-links', 'verify-patch']
            },
            'extract': {
                'script': 'enhanced_build_story_cache.py',
                'args': [],
                'required_args': ['root', 'out'],
                'flags': ['fallback-playwright']
            },
            'serve': {
                'script': 'local_server_offline.py',
                'args': [],
                'required_args': ['root'],
                'flags': ['cache-dir', 'log-requests', 'spa-mode', 'enable-cors']
            }
        }
        
        if step_name not in step_map:
            print(f"❌ Unknown step: {step_name}")
            print("Run 'python downloader.py list-steps' to see available steps")
            return False
        
        step_info = step_map[step_name]
        script = self.script_dir / step_info['script']
        
        # Build command
        cmd = [sys.executable, str(script)]
        
        # Add positional arguments
        if step_info['args']:
            cmd.extend(step_info['args'])
        
        # Add required arguments
        for req_arg in step_info['required_args']:
            if req_arg == 'root' or req_arg == 'root-dir':
                cmd.extend(['--root', out_dir])
            elif req_arg == 'out' or req_arg == 'output':
                cmd.extend(['--out', str(Path(out_dir) / 'api_cache')])
            elif req_arg == 'out-dir':
                cmd.extend(['--out-dir', out_dir])
            elif req_arg == 'input':
                cmd.extend(['--input', str(Path(out_dir) / 'failed_urls.json')])
            elif req_arg == 'site-base':
                if url:
                    cmd.extend(['--site-base', url])
            else:
                # Try to get from options
                val = options.get(req_arg.replace('-', '_'))
                if val:
                    cmd.extend([f'--{req_arg}', str(val)])
        
        # Add flags
        for flag in step_info['flags']:
            flag_option = flag.replace('-', '_')
            if options.get(flag_option):
                cmd.append(f'--{flag}')
        
        # Add common options
        if 'max-depth' in step_info['required_args']:
            cmd.extend(['--max-depth', '10'])
        if 'timeout' in step_info['required_args']:
            cmd.extend(['--timeout', '60'])
        if 'workers' in step_info['required_args']:
            cmd.extend(['--workers', '2'])
        
        print(f"\n▶️  Running step: {step_name}")
        print("="*80)
        
        return self.run_command(cmd)


def create_parser():
    """Create argument parser"""
    parser = argparse.ArgumentParser(
        description='Unified CLI for Super Robust Downloader',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Command to execute')
    
    # run command
    run_parser = subparsers.add_parser('run', help='Run full download workflow')
    run_parser.add_argument('url', help='URL to download')
    run_parser.add_argument('--out-dir', default='downloaded_site', help='Output directory')
    run_parser.add_argument('--resume', action='store_true', help='Resume interrupted download')
    
    # resume command
    resume_parser = subparsers.add_parser('resume', help='Resume interrupted download')
    resume_parser.add_argument('url', help='URL of interrupted download')
    resume_parser.add_argument('--out-dir', default='downloaded_site', help='Output directory')
    
    # step command
    step_parser = subparsers.add_parser('step', help='Run individual step')
    step_parser.add_argument('step_name', 
                           choices=['download', 'normalize', 'retry', 'process', 'extract', 'serve'],
                           help='Name of step to run')
    step_parser.add_argument('url', nargs='?', help='URL (required for some steps)')
    step_parser.add_argument('--out-dir', default='downloaded_site', help='Output directory')
    
    # Add common options
    for p in [run_parser, resume_parser, step_parser]:
        p.add_argument('--url' if p not in [run_parser, resume_parser, step_parser] else None, 
                      nargs='?', help='URL of the site')
        p.add_argument('--anti-detection', action='store_true', help='Enable anti-detection')
        p.add_argument('--random-delays', action='store_true', help='Add random delays')
        p.add_argument('--capture-iframes', action='store_true', help='Capture iframe content')
        p.add_argument('--capture-service-workers', action='store_true', help='Capture service workers')
        p.add_argument('--max-concurrent', type=int, default=5, help='Max concurrent downloads')
        p.add_argument('--apply', action='store_true', help='Apply offline processing changes')
        p.add_argument('--remove-tracking', action='store_true', help='Remove tracking scripts')
        p.add_argument('--download-fonts', action='store_true', help='Download fonts locally')
        p.add_argument('--download-cdn-libs', action='store_true', help='Download CDN libraries')
        p.add_argument('--remove-dead-links', action='store_true', help='Remove dead links')
        p.add_argument('--verify-patch', action='store_true', help='Verify offline patches')
        p.add_argument('--fallback-playwright', action='store_true', help='Use Playwright fallback')
        p.add_argument('--log-requests', action='store_true', help='Log all server requests')
        p.add_argument('--spa-mode', action='store_true', help='Enable SPA mode')
        p.add_argument('--enable-cors', action='store_true', help='Enable CORS headers')
        p.add_argument('--cache-dir', default='api_cache', help='Cache directory')
    
    # list-steps command
    subparsers.add_parser('list-steps', help='List available steps')
    
    return parser


def main():
    """Main entry point"""
    parser = create_parser()
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    cli = DownloaderCLI()
    
    if args.command == 'list-steps':
        cli.list_steps()
        return
    
    # Convert args to dict
    options = {k: v for k, v in vars(args).items() if k not in ['command', 'step_name', 'url'] and v is not None}
    
    if args.command == 'run':
        success = cli.run_full(args.url, **options)
        sys.exit(0 if success else 1)
    
    elif args.command == 'resume':
        success = cli.run_resume(args.url, **options)
        sys.exit(0 if success else 1)
    
    elif args.command == 'step':
        if not args.step_name:
            print("❌ Step name required")
            parser.print_help()
            sys.exit(1)
        
        url = args.url if args.url else options.get('url')
        success = cli.run_step(args.step_name, url=url, **options)
        sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
