#!/usr/bin/env python3
"""
run_offline_download.py - Master script for complete offline site download and processing

This script orchestrates the entire process of downloading a website and making it
work 100% offline. It combines all the enhanced tools into a single workflow:

1. Enhanced site download with anti-detection
2. Comprehensive offline processing
3. Dynamic data extraction
4. 100% offline server setup

Usage:
    python run_offline_download.py [options] <url>

Basic Usage:
    python run_offline_download.py https://example.com

Advanced Usage:
    python run_offline_download.py --deep --full-offline --anti-detection https://example.com

Options:
    --out-dir DIR         Output directory (default: offline_site)
    --deep                Enable deep download with all features
    --full-offline        Apply all offline processing steps
    --anti-detection      Enable anti-detection features
    --extract-data        Extract dynamic data (APIs, etc.)
    --start-server        Start offline server after processing
    --server-port PORT    Port for offline server (default: 8000)
    --config FILE         Load configuration from JSON file
    --resume              Resume from checkpoint if available
    --clean               Clean output directory before starting
    --report              Generate detailed report
"""

import os
import sys
import json
import argparse
import subprocess
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime
import shutil

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class OfflineDownloadConfig:
    """Configuration for offline download process"""
    
    def __init__(self, url: str, out_dir: Path = Path('offline_site')):
        self.url = url
        self.out_dir = Path(out_dir)
        
        # Download settings
        self.deep_download = False
        self.anti_detection = False
        self.max_depth = 10
        self.timeout = 30
        self.workers = 4
        
        # Offline processing settings
        self.full_offline = False
        self.remove_tracking = True
        self.download_fonts = True
        self.download_cdn_libs = True
        self.remove_comments = False
        self.remove_dead_links = True
        self.verify_patch = True
        
        # Data extraction settings
        self.extract_data = False
        self.payload_var = "window.__NUXT__"
        self.story_key = "full_slug"
        self.cache_dir = "api_cache"
        
        # Server settings
        self.start_server = False
        self.server_port = 8000
        self.server_host = "0.0.0.0"
        self.spa_mode = True
        
        # General settings
        self.resume = False
        self.clean = False
        self.report = True
        self.checkpoint_file = None
        self.log_file = None

class OfflineDownloadOrchestrator:
    """Orchestrates the complete offline download process"""
    
    def __init__(self, config: OfflineDownloadConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.process_log = []
        self.start_time = datetime.now()
        
        # Set up paths
        self.download_dir = self.config.out_dir / 'downloaded'
        self.processed_dir = self.config.out_dir / 'processed'
        self.cache_dir = self.config.out_dir / self.config.cache_dir
        self.reports_dir = self.config.out_dir / 'reports'
        
        # Set checkpoint and log files
        if self.config.checkpoint_file is None:
            self.config.checkpoint_file = self.config.out_dir / 'checkpoint.json'
        if self.config.log_file is None:
            self.config.log_file = self.config.out_dir / 'process.log'
    
    def run(self):
        """Run the complete offline download process"""
        try:
            self.logger.info(f"Starting offline download process for {self.config.url}")
            self.logger.info(f"Output directory: {self.config.out_dir}")
            
            # Setup
            self._setup_directories()
            
            # Step 1: Download site
            if not self._should_skip_step('download'):
                self._download_site()
            else:
                self.logger.info("Skipping download step (resume mode)")
            
            # Step 2: Process for offline use
            if not self._should_skip_step('process'):
                self._process_for_offline()
            else:
                self.logger.info("Skipping processing step (resume mode)")
            
            # Step 3: Extract dynamic data
            if self.config.extract_data and not self._should_skip_step('extract'):
                self._extract_dynamic_data()
            else:
                self.logger.info("Skipping data extraction step")
            
            # Step 4: Start server (if requested)
            if self.config.start_server:
                self._start_offline_server()
            
            # Generate final report
            if self.config.report:
                self._generate_final_report()
            
            self.logger.info("Offline download process completed successfully!")
            
        except Exception as e:
            self.logger.error(f"Process failed: {e}")
            self._save_checkpoint()
            raise
    
    def _setup_directories(self):
        """Setup required directories"""
        self.logger.info("Setting up directories...")
        
        # Clean output directory if requested
        if self.config.clean and self.config.out_dir.exists():
            self.logger.info(f"Cleaning output directory: {self.config.out_dir}")
            shutil.rmtree(self.config.out_dir)
        
        # Create directories
        directories = [
            self.config.out_dir,
            self.download_dir,
            self.processed_dir,
            self.cache_dir,
            self.reports_dir
        ]
        
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
        
        self.logger.info("Directories setup complete")
    
    def _should_skip_step(self, step: str) -> bool:
        """Check if step should be skipped based on resume mode and checkpoint"""
        if not self.config.resume:
            return False
        
        checkpoint = self._load_checkpoint()
        return checkpoint.get('completed_steps', {}).get(step, False)
    
    def _download_site(self):
        """Download the site using enhanced recover script"""
        self.logger.info("Step 1: Downloading site...")
        
        # Get the directory where this script is located
        script_dir = Path(__file__).parent
        enhanced_script = script_dir / 'enhanced_recover_site.py'
        
        if not enhanced_script.exists():
            self.logger.error(f"enhanced_recover_site.py not found at {enhanced_script}")
            raise FileNotFoundError(f"enhanced_recover_site.py not found at {enhanced_script}")
        
        cmd = [
            sys.executable, str(enhanced_script),
            self.config.url,
            '--out-dir', str(self.download_dir),
            '--max-depth', str(self.config.max_depth),
            '--timeout', str(self.config.timeout),
            '--workers', str(self.config.workers),
            '--checkpoint', str(self.config.checkpoint_file),
            '--log', str(self.config.log_file)
        ]
        
        # Add anti-detection flags
        if self.config.anti_detection:
            cmd.extend(['--anti-detection', '--random-delays'])
        
        # Add deep download flags
        if self.config.deep_download:
            cmd.extend(['--capture-iframes', '--capture-service-workers'])
        
        self.logger.info(f"Running download command: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            self.logger.info("Download completed successfully")
            self.process_log.append({
                'step': 'download',
                'status': 'success',
                'timestamp': datetime.now().isoformat(),
                'output': result.stdout
            })
            
            # Mark step as completed
            self._mark_step_completed('download')
            
        except subprocess.CalledProcessError as e:
            self.logger.error(f"Download failed: {e}")
            self.logger.error(f"Error output: {e.stderr}")
            self.process_log.append({
                'step': 'download',
                'status': 'failed',
                'timestamp': datetime.now().isoformat(),
                'error': str(e),
                'stderr': e.stderr
            })
            raise
    
    def _process_for_offline(self):
        """Process downloaded site for offline use"""
        self.logger.info("Step 2: Processing site for offline use...")
        
        # Get the directory where this script is located
        script_dir = Path(__file__).parent
        offline_script = script_dir / 'enhanced_make_site_offline.py'
        
        if not offline_script.exists():
            self.logger.error(f"enhanced_make_site_offline.py not found at {offline_script}")
            raise FileNotFoundError(f"enhanced_make_site_offline.py not found at {offline_script}")
        
        cmd = [
            sys.executable, str(offline_script),
            '--root', str(self.download_dir),
            '--site-base', self.config.url,
            '--apply',
            '--report', str(self.reports_dir / 'offline_report.json')
        ]
        
        # Add offline processing flags
        if self.config.remove_tracking:
            cmd.append('--remove-tracking')
        if self.config.download_fonts:
            cmd.append('--download-fonts')
        if self.config.download_cdn_libs:
            cmd.append('--download-cdn-libs')
        if self.config.remove_comments:
            cmd.append('--remove-comments')
        if self.config.remove_dead_links:
            cmd.append('--remove-dead-links')
        if self.config.verify_patch:
            cmd.append('--verify-patch')
        
        self.logger.info(f"Running offline processing command: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            self.logger.info("Offline processing completed successfully")
            self.process_log.append({
                'step': 'process',
                'status': 'success',
                'timestamp': datetime.now().isoformat(),
                'output': result.stdout
            })
            
            # Copy processed files to final directory
            self._copy_processed_files()
            
            # Mark step as completed
            self._mark_step_completed('process')
            
        except subprocess.CalledProcessError as e:
            self.logger.error(f"Offline processing failed: {e}")
            self.logger.error(f"Error output: {e.stderr}")
            self.process_log.append({
                'step': 'process',
                'status': 'failed',
                'timestamp': datetime.now().isoformat(),
                'error': str(e),
                'stderr': e.stderr
            })
            raise
    
    def _copy_processed_files(self):
        """Copy processed files to final directory"""
        self.logger.info("Copying processed files to final directory...")
        
        # Copy all files from download_dir to processed_dir
        for item in self.download_dir.rglob('*'):
            if item.is_file():
                rel_path = item.relative_to(self.download_dir)
                dest_path = self.processed_dir / rel_path
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, dest_path)
        
        self.logger.info("Files copied successfully")
    
    def _extract_dynamic_data(self):
        """Extract dynamic data from processed site"""
        self.logger.info("Step 3: Extracting dynamic data...")
        
        # Get the directory where this script is located
        script_dir = Path(__file__).parent
        cache_script = script_dir / 'enhanced_build_story_cache.py'
        
        if not cache_script.exists():
            self.logger.error(f"enhanced_build_story_cache.py not found at {cache_script}")
            raise FileNotFoundError(f"enhanced_build_story_cache.py not found at {cache_script}")
        
        cmd = [
            sys.executable, str(cache_script),
            '--root', str(self.processed_dir),
            '--out', str(self.cache_dir),
            '--payload-var', self.config.payload_var,
            '--story-key', self.config.story_key,
            '--fallback-playwright',
            '--report', str(self.reports_dir / 'extraction_report.json')
        ]
        
        if self.config.deep_download:
            cmd.append('--deep-extraction')
        
        self.logger.info(f"Running data extraction command: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            self.logger.info("Data extraction completed successfully")
            self.process_log.append({
                'step': 'extract',
                'status': 'success',
                'timestamp': datetime.now().isoformat(),
                'output': result.stdout
            })
            
            # Mark step as completed
            self._mark_step_completed('extract')
            
        except subprocess.CalledProcessError as e:
            self.logger.error(f"Data extraction failed: {e}")
            self.logger.error(f"Error output: {e.stderr}")
            self.process_log.append({
                'step': 'extract',
                'status': 'failed',
                'timestamp': datetime.now().isoformat(),
                'error': str(e),
                'stderr': e.stderr
            })
            # Don't raise - extraction failure shouldn't stop the process
    
    def _start_offline_server(self):
        """Start the offline server"""
        self.logger.info("Step 4: Starting offline server...")
        
        # Get the directory where this script is located
        script_dir = Path(__file__).parent
        server_script = script_dir / 'local_server_offline.py'
        
        if not server_script.exists():
            self.logger.error(f"local_server_offline.py not found at {server_script}")
            raise FileNotFoundError(f"local_server_offline.py not found at {server_script}")
        
        cmd = [
            sys.executable, str(server_script),
            '--root', str(self.processed_dir),
            '--port', str(self.config.server_port),
            '--host', self.config.server_host,
            '--cache-dir', self.config.cache_dir,
            '--log-requests'
        ]
        
        if self.config.spa_mode:
            cmd.append('--spa-mode')
        
        self.logger.info(f"Starting server with command: {' '.join(cmd)}")
        self.logger.info(f"Server will be available at: http://{self.config.server_host}:{self.config.server_port}")
        
        # Start server in background
        try:
            self.server_process = subprocess.Popen(cmd)
            self.logger.info("Offline server started successfully")
            self.process_log.append({
                'step': 'server',
                'status': 'started',
                'timestamp': datetime.now().isoformat(),
                'port': self.config.server_port,
                'host': self.config.server_host
            })
            
        except Exception as e:
            self.logger.error(f"Failed to start server: {e}")
            self.process_log.append({
                'step': 'server',
                'status': 'failed',
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            })
    
    def _generate_final_report(self):
        """Generate final process report"""
        self.logger.info("Generating final report...")
        
        end_time = datetime.now()
        duration = end_time - self.start_time
        
        report = {
            'process_info': {
                'url': self.config.url,
                'start_time': self.start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'duration_seconds': duration.total_seconds(),
                'duration_formatted': str(duration).split('.')[0]
            },
            'config': {
                'deep_download': self.config.deep_download,
                'anti_detection': self.config.anti_detection,
                'full_offline': self.config.full_offline,
                'extract_data': self.config.extract_data,
                'start_server': self.config.start_server
            },
            'directories': {
                'output': str(self.config.out_dir),
                'downloaded': str(self.download_dir),
                'processed': str(self.processed_dir),
                'cache': str(self.cache_dir),
                'reports': str(self.reports_dir)
            },
            'process_log': self.process_log,
            'summary': {
                'total_steps': len(self.process_log),
                'successful_steps': len([p for p in self.process_log if p['status'] == 'success']),
                'failed_steps': len([p for p in self.process_log if p['status'] == 'failed']),
                'server_running': self.config.start_server and hasattr(self, 'server_process')
            }
        }
        
        # Save report
        report_file = self.reports_dir / 'final_report.json'
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        self.logger.info(f"Final report saved to: {report_file}")
        
        # Print summary
        self._print_summary(report)
    
    def _print_summary(self, report: Dict):
        """Print process summary"""
        print("\n" + "="*60)
        print("OFFLINE DOWNLOAD PROCESS SUMMARY")
        print("="*60)
        print(f"URL: {report['process_info']['url']}")
        print(f"Duration: {report['process_info']['duration_formatted']}")
        print(f"Output Directory: {report['directories']['output']}")
        print(f"Steps Completed: {report['summary']['successful_steps']}/{report['summary']['total_steps']}")
        
        if report['summary']['server_running']:
            print(f"Server Running: http://{self.config.server_host}:{self.config.server_port}")
        
        print("\nDirectories:")
        for name, path in report['directories'].items():
            print(f"  {name.title()}: {path}")
        
        print("\nProcess Steps:")
        for step in self.process_log:
            status_icon = "✓" if step['status'] == 'success' else "✗" if step['status'] == 'failed' else "→"
            print(f"  {status_icon} {step['step'].title()}: {step['status']}")
        
        print("="*60)
    
    def _load_checkpoint(self) -> Dict:
        """Load checkpoint data"""
        if not self.config.checkpoint_file.exists():
            return {}
        
        try:
            with open(self.config.checkpoint_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            self.logger.warning(f"Failed to load checkpoint: {e}")
            return {}
    
    def _save_checkpoint(self):
        """Save checkpoint data"""
        checkpoint = {
            'url': self.config.url,
            'timestamp': datetime.now().isoformat(),
            'completed_steps': {},
            'process_log': self.process_log
        }
        
        # Mark completed steps
        for step in self.process_log:
            if step['status'] == 'success':
                checkpoint['completed_steps'][step['step']] = True
        
        try:
            with open(self.config.checkpoint_file, 'w') as f:
                json.dump(checkpoint, f, indent=2)
        except Exception as e:
            self.logger.warning(f"Failed to save checkpoint: {e}")
    
    def _mark_step_completed(self, step: str):
        """Mark a step as completed"""
        checkpoint = self._load_checkpoint()
        checkpoint['completed_steps'] = checkpoint.get('completed_steps', {})
        checkpoint['completed_steps'][step] = True
        checkpoint['timestamp'] = datetime.now().isoformat()
        
        try:
            with open(self.config.checkpoint_file, 'w') as f:
                json.dump(checkpoint, f, indent=2)
        except Exception as e:
            self.logger.warning(f"Failed to update checkpoint: {e}")

def load_config_from_file(config_file: Path) -> Dict[str, Any]:
    """Load configuration from JSON file"""
    try:
        with open(config_file, 'r') as f:
            return json.load(f)
    except Exception as e:
        logging.error(f"Failed to load config file {config_file}: {e}")
        return {}

def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    
    parser.add_argument('url', help='URL to download and make offline')
    parser.add_argument('--out-dir', type=Path, default=Path('offline_site'),
                       help='Output directory')
    parser.add_argument('--deep', action='store_true',
                       help='Enable deep download with all features')
    parser.add_argument('--full-offline', action='store_true',
                       help='Apply all offline processing steps')
    parser.add_argument('--anti-detection', action='store_true',
                       help='Enable anti-detection features')
    parser.add_argument('--extract-data', action='store_true',
                       help='Extract dynamic data (APIs, etc.)')
    parser.add_argument('--start-server', action='store_true',
                       help='Start offline server after processing')
    parser.add_argument('--server-port', type=int, default=8000,
                       help='Port for offline server')
    parser.add_argument('--config', type=Path,
                       help='Load configuration from JSON file')
    parser.add_argument('--resume', action='store_true',
                       help='Resume from checkpoint if available')
    parser.add_argument('--clean', action='store_true',
                       help='Clean output directory before starting')
    parser.add_argument('--report', action='store_true', default=True,
                       help='Generate detailed report')
    
    args = parser.parse_args()
    
    # Create configuration
    config = OfflineDownloadConfig(args.url, args.out_dir)
    
    # Load config from file if provided
    if args.config:
        file_config = load_config_from_file(args.config)
        # Apply file config to our config object
        for key, value in file_config.items():
            if hasattr(config, key):
                setattr(config, key, value)
    
    # Apply command line arguments
    config.deep_download = args.deep
    config.full_offline = args.full_offline
    config.anti_detection = args.anti_detection
    config.extract_data = args.extract_data
    config.start_server = args.start_server
    config.server_port = args.server_port
    config.resume = args.resume
    config.clean = args.clean
    config.report = args.report
    
    # Auto-enable features based on flags
    if args.deep:
        config.anti_detection = True
        config.extract_data = True
    
    if args.full_offline:
        config.remove_tracking = True
        config.download_fonts = True
        config.download_cdn_libs = True
        config.remove_dead_links = True
        config.verify_patch = True
    
    # Create orchestrator and run
    orchestrator = OfflineDownloadOrchestrator(config)
    
    try:
        orchestrator.run()
    except KeyboardInterrupt:
        print("\nProcess interrupted by user")
        orchestrator._save_checkpoint()
        sys.exit(1)
    except Exception as e:
        print(f"\nProcess failed: {e}")
        orchestrator._save_checkpoint()
        sys.exit(1)

if __name__ == '__main__':
    main()
