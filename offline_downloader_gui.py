#!/usr/bin/env python3
"""
offline_downloader_gui.py - Graphical User Interface for Offline Site Downloader

A simple GUI application that provides an easy-to-use interface for the offline
site downloader system. Built with tkinter for maximum compatibility.

Features:
- Simple URL input and output directory selection
- Checkbox options for different features
- Real-time progress display
- Log output window
- Start/stop server functionality

Usage:
    python offline_downloader_gui.py
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import subprocess
import os
import sys
import json
from pathlib import Path
from datetime import datetime
import webbrowser

class OfflineDownloaderGUI:
    """Main GUI application class"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Offline Site Downloader")
        self.root.geometry("800x700")
        self.root.resizable(True, True)
        
        # Variables
        self.url_var = tk.StringVar()
        self.output_dir_var = tk.StringVar(value="offline_site")
        self.server_port_var = tk.StringVar(value="8000")
        
        # Options
        self.deep_download_var = tk.BooleanVar()
        self.full_offline_var = tk.BooleanVar()
        self.anti_detection_var = tk.BooleanVar()
        self.extract_data_var = tk.BooleanVar()
        self.start_server_var = tk.BooleanVar()
        self.clean_var = tk.BooleanVar()
        
        # Process tracking
        self.process = None
        self.server_process = None
        self.is_running = False
        
        self.setup_ui()
    
    def setup_ui(self):
        """Setup the user interface"""
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        
        # Title
        title_label = ttk.Label(main_frame, text="Offline Site Downloader", 
                               font=("Arial", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 20))
        
        # URL input
        ttk.Label(main_frame, text="Website URL:").grid(row=1, column=0, sticky=tk.W, pady=5)
        url_entry = ttk.Entry(main_frame, textvariable=self.url_var, width=50)
        url_entry.grid(row=1, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
        
        # Output directory
        ttk.Label(main_frame, text="Output Directory:").grid(row=2, column=0, sticky=tk.W, pady=5)
        output_frame = ttk.Frame(main_frame)
        output_frame.grid(row=2, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
        output_frame.columnconfigure(0, weight=1)
        
        output_entry = ttk.Entry(output_frame, textvariable=self.output_dir_var)
        output_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        
        browse_btn = ttk.Button(output_frame, text="Browse", command=self.browse_output_dir)
        browse_btn.grid(row=0, column=1)
        
        # Options frame
        options_frame = ttk.LabelFrame(main_frame, text="Options", padding="10")
        options_frame.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=20)
        options_frame.columnconfigure(0, weight=1)
        options_frame.columnconfigure(1, weight=1)
        
        # Left column options
        ttk.Checkbutton(options_frame, text="Deep Download", 
                       variable=self.deep_download_var).grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Checkbutton(options_frame, text="Full Offline Processing", 
                       variable=self.full_offline_var).grid(row=1, column=0, sticky=tk.W, pady=2)
        ttk.Checkbutton(options_frame, text="Anti-Detection", 
                       variable=self.anti_detection_var).grid(row=2, column=0, sticky=tk.W, pady=2)
        
        # Right column options
        ttk.Checkbutton(options_frame, text="Extract Dynamic Data", 
                       variable=self.extract_data_var).grid(row=0, column=1, sticky=tk.W, pady=2)
        ttk.Checkbutton(options_frame, text="Start Server After Download", 
                       variable=self.start_server_var).grid(row=1, column=1, sticky=tk.W, pady=2)
        ttk.Checkbutton(options_frame, text="Clean Output Directory", 
                       variable=self.clean_var).grid(row=2, column=1, sticky=tk.W, pady=2)
        
        # Server settings
        server_frame = ttk.LabelFrame(main_frame, text="Server Settings", padding="10")
        server_frame.grid(row=4, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        
        ttk.Label(server_frame, text="Server Port:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        port_entry = ttk.Entry(server_frame, textvariable=self.server_port_var, width=10)
        port_entry.grid(row=0, column=1, sticky=tk.W)
        
        # Control buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=5, column=0, columnspan=3, pady=20)
        
        self.start_btn = ttk.Button(button_frame, text="Start Download", 
                                   command=self.start_download, style="Accent.TButton")
        self.start_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        self.stop_btn = ttk.Button(button_frame, text="Stop", 
                                  command=self.stop_download, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        self.open_server_btn = ttk.Button(button_frame, text="Open Server", 
                                         command=self.open_server, state=tk.DISABLED)
        self.open_server_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        self.open_output_btn = ttk.Button(button_frame, text="Open Output", 
                                         command=self.open_output_dir)
        self.open_output_btn.pack(side=tk.LEFT)
        
        # Progress bar
        self.progress_var = tk.StringVar(value="Ready")
        progress_label = ttk.Label(main_frame, textvariable=self.progress_var)
        progress_label.grid(row=6, column=0, columnspan=3, pady=(10, 5))
        
        self.progress_bar = ttk.Progressbar(main_frame, mode='indeterminate')
        self.progress_bar.grid(row=7, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # Log output
        log_frame = ttk.LabelFrame(main_frame, text="Log Output", padding="5")
        log_frame.grid(row=8, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=10)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, width=80)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure main frame row weights
        main_frame.rowconfigure(8, weight=1)
    
    def browse_output_dir(self):
        """Browse for output directory"""
        directory = filedialog.askdirectory(initialdir=self.output_dir_var.get())
        if directory:
            self.output_dir_var.set(directory)
    
    def start_download(self):
        """Start the download process"""
        if not self.url_var.get().strip():
            messagebox.showerror("Error", "Please enter a URL")
            return
        
        if not self.output_dir_var.get().strip():
            messagebox.showerror("Error", "Please select an output directory")
            return
        
        # Validate URL
        url = self.url_var.get().strip()
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
            self.url_var.set(url)
        
        # Build command
        cmd = [
            sys.executable, 'run_offline_download.py',
            url,
            '--out-dir', self.output_dir_var.get()
        ]
        
        # Add options
        if self.deep_download_var.get():
            cmd.append('--deep')
        if self.full_offline_var.get():
            cmd.append('--full-offline')
        if self.anti_detection_var.get():
            cmd.append('--anti-detection')
        if self.extract_data_var.get():
            cmd.append('--extract-data')
        if self.start_server_var.get():
            cmd.append('--start-server')
            cmd.extend(['--server-port', self.server_port_var.get()])
        if self.clean_var.get():
            cmd.append('--clean')
        
        # Update UI
        self.is_running = True
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.progress_bar.start()
        self.progress_var.set("Starting download...")
        self.log_text.delete(1.0, tk.END)
        
        # Start process in thread
        self.download_thread = threading.Thread(target=self.run_download, args=(cmd,))
        self.download_thread.daemon = True
        self.download_thread.start()
    
    def run_download(self, cmd):
        """Run the download process in a separate thread"""
        try:
            self.log_message(f"Starting command: {' '.join(cmd)}")
            
            # Start process
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True
            )
            
            # Read output line by line
            for line in iter(self.process.stdout.readline, ''):
                if not self.is_running:
                    break
                
                self.root.after(0, lambda l=line: self.log_message(l.strip()))
            
            # Wait for process to complete
            return_code = self.process.wait()
            
            if self.is_running:
                if return_code == 0:
                    self.root.after(0, self.download_completed)
                else:
                    self.root.after(0, lambda: self.download_failed(f"Process exited with code {return_code}"))
        
        except Exception as e:
            if self.is_running:
                self.root.after(0, lambda: self.download_failed(str(e)))
    
    def stop_download(self):
        """Stop the download process"""
        self.is_running = False
        
        if self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
            except Exception as e:
                self.log_message(f"Error stopping process: {e}")
        
        self.download_stopped()
    
    def download_completed(self):
        """Handle successful download completion"""
        self.log_message("Download completed successfully!")
        self.progress_var.set("Download completed!")
        
        # Enable server button if server was started
        if self.start_server_var.get():
            self.open_server_btn.config(state=tk.NORMAL)
        
        self.download_stopped()
    
    def download_failed(self, error):
        """Handle download failure"""
        self.log_message(f"Download failed: {error}")
        self.progress_var.set("Download failed!")
        self.download_stopped()
    
    def download_stopped(self):
        """Handle download stop/completion"""
        self.is_running = False
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.progress_bar.stop()
        
        if self.process:
            self.process = None
    
    def open_server(self):
        """Open the offline server in browser"""
        port = self.server_port_var.get()
        url = f"http://localhost:{port}"
        webbrowser.open(url)
    
    def open_output_dir(self):
        """Open the output directory in file explorer"""
        output_dir = Path(self.output_dir_var.get())
        if output_dir.exists():
            if sys.platform == "win32":
                os.startfile(output_dir)
            elif sys.platform == "darwin":
                subprocess.run(["open", str(output_dir)])
            else:
                subprocess.run(["xdg-open", str(output_dir)])
        else:
            messagebox.showwarning("Warning", "Output directory does not exist yet")
    
    def log_message(self, message):
        """Add a message to the log"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()

def main():
    """Main function"""
    root = tk.Tk()
    
    # Set style
    style = ttk.Style()
    try:
        style.theme_use('clam')
    except:
        pass
    
    # Create and run app
    app = OfflineDownloaderGUI(root)
    
    # Center window
    root.update_idletasks()
    x = (root.winfo_screenwidth() // 2) - (root.winfo_width() // 2)
    y = (root.winfo_screenheight() // 2) - (root.winfo_height() // 2)
    root.geometry(f"+{x}+{y}")
    
    root.mainloop()

if __name__ == '__main__':
    main()
