import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
from pathlib import Path
import logging
from datetime import datetime
import platform

class FileOrganizerGUI:
    """Modern GUI for File Organizer"""
    
    def __init__(self, organizer, config):
        self.organizer = organizer
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Create main window
        self.root = tk.Tk()
        self.root.title("Ultimate File Organizer - Cross Platform")
        self.root.geometry("900x700")
        self.root.minsize(800, 600)
        
        # Set theme based on OS
        self._setup_theme()
        
        # Variables
        self.source_folder = tk.StringVar()
        self.organize_method = tk.StringVar(value="category")
        self.is_organizing = False
        
        self._create_widgets()
        
    def _setup_theme(self):
        """Setup theme based on operating system"""
        system = platform.system().lower()
        
        try:
            if system == 'windows':
                self.root.tk.call('source', 'azure.tcl')
                self.root.tk.call('set_theme', 'dark')
            elif system == 'darwin':  # macOS
                style = ttk.Style()
                style.theme_use('aqua')
            else:  # Linux
                style = ttk.Style()
                style.theme_use('clam')
        except:
            # Fallback to default theme
            pass
    
    def _create_widgets(self):
        """Create all GUI widgets"""
        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(4, weight=1)
        
        # Title
        title_label = ttk.Label(main_frame, 
                               text="Ultimate File Organizer", 
                               font=('Arial', 16, 'bold'))
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 20))
        
        # Source folder selection
        ttk.Label(main_frame, text="Source Folder:").grid(row=1, column=0, sticky=tk.W, pady=5)
        
        folder_frame = ttk.Frame(main_frame)
        folder_frame.grid(row=1, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        folder_frame.columnconfigure(0, weight=1)
        
        ttk.Entry(folder_frame, textvariable=self.source_folder).grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        ttk.Button(folder_frame, text="Browse", command=self._browse_folder).grid(row=0, column=1)
        
        # Organization method
        ttk.Label(main_frame, text="Organize By:").grid(row=2, column=0, sticky=tk.W, pady=5)
        
        method_frame = ttk.Frame(main_frame)
        method_frame.grid(row=2, column=1, sticky=tk.W, pady=5)
        
        methods = [
            ("By Category", "category"),
            ("By Date", "date"),
            ("By Extension", "extension"),
            ("By Size", "size")
        ]
        
        for i, (text, value) in enumerate(methods):
            ttk.Radiobutton(method_frame, text=text, variable=self.organize_method, 
                           value=value).grid(row=0, column=i, padx=5)
        
        # Action buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=3, column=0, columnspan=3, pady=10)
        
        ttk.Button(button_frame, text="Organize Files", 
                  command=self._organize_files).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Show Statistics", 
                  command=self._show_statistics).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Find Duplicates", 
                  command=self._find_duplicates).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Clear Log", 
                  command=self._clear_log).pack(side=tk.LEFT, padx=5)
        
        # Progress bar
        self.progress = ttk.Progressbar(main_frame, mode='indeterminate')
        self.progress.grid(row=4, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        
        # Log area
        log_frame = ttk.LabelFrame(main_frame, text="Activity Log", padding="5")
        log_frame.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=10)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, width=80)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var, relief=tk.SUNKEN)
        status_bar.grid(row=6, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(5, 0))
    
    def _browse_folder(self):
        """Browse for source folder"""
        folder = filedialog.askdirectory()
        if folder:
            self.source_folder.set(folder)
            self._log_message(f"Selected folder: {folder}")
    
    def _organize_files(self):
        """Organize files in the selected folder"""
        if self.is_organizing:
            return
            
        source_folder = self.source_folder.get()
        if not source_folder:
            messagebox.showerror("Error", "Please select a source folder")
            return
        
        if not Path(source_folder).exists():
            messagebox.showerror("Error", "Selected folder does not exist")
            return
        
        # Start organization in separate thread
        self.is_organizing = True
        self.progress.start()
        self.status_var.set("Organizing files...")
        
        thread = threading.Thread(target=self._organize_thread)
        thread.daemon = True
        thread.start()
    
    def _organize_thread(self):
        """Thread for file organization"""
        try:
            source_folder = self.source_folder.get()
            organize_method = self.organize_method.get()
            
            self._log_message(f"Starting organization of: {source_folder}")
            self._log_message(f"Method: {organize_method}")
            self._log_message("-" * 50)
            
            results = self.organizer.organize_folder(source_folder, organize_method)
            
            # Update UI in main thread
            self.root.after(0, self._organization_complete, results)
            
        except Exception as e:
            self.root.after(0, self._organization_error, str(e))
    
    def _organization_complete(self, results):
        """Handle organization completion"""
        self.progress.stop()
        self.is_organizing = False
        self.status_var.set("Organization complete")
        
        self._log_message(f"Organization completed!")
        self._log_message(f"Total files processed: {results['total_files']}")
        self._log_message(f"Files moved: {results['moved_files']}")
        self._log_message(f"Folders created: {results['created_folders']}")
        
        if results['errors']:
            self._log_message("Errors encountered:")
            for error in results['errors']:
                self._log_message(f"  - {error}")
        
        self._log_message("-" * 50)
        
        messagebox.showinfo("Success", 
                          f"Organization complete!\n"
                          f"Files processed: {results['total_files']}\n"
                          f"Files moved: {results['moved_files']}")
    
    def _organization_error(self, error_message):
        """Handle organization errors"""
        self.progress.stop()
        self.is_organizing = False
        self.status_var.set("Organization failed")
        
        self._log_message(f"ERROR: {error_message}")
        messagebox.showerror("Error", f"Organization failed:\n{error_message}")
    
    def _show_statistics(self):
        """Show folder statistics"""
        source_folder = self.source_folder.get()
        if not source_folder:
            messagebox.showerror("Error", "Please select a source folder")
            return
        
        if not Path(source_folder).exists():
            messagebox.showerror("Error", "Selected folder does not exist")
            return
        
        try:
            stats = self.organizer.get_folder_stats(source_folder)
            self._display_statistics(stats)
        except Exception as e:
            messagebox.showerror("Error", f"Could not get statistics: {str(e)}")
    
    def _display_statistics(self, stats):
        """Display folder statistics in a new window"""
        stats_window = tk.Toplevel(self.root)
        stats_window.title("Folder Statistics")
        stats_window.geometry("600x500")
        
        # Create notebook for tabs
        notebook = ttk.Notebook(stats_window)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Summary tab
        summary_frame = ttk.Frame(notebook, padding="10")
        notebook.add(summary_frame, text="Summary")
        
        ttk.Label(summary_frame, text=f"Total Files: {stats['total_files']}", 
                 font=('Arial', 11)).pack(anchor=tk.W, pady=2)
        
        total_size_mb = stats['total_size'] / (1024 * 1024)
        ttk.Label(summary_frame, text=f"Total Size: {total_size_mb:.2f} MB", 
                 font=('Arial', 11)).pack(anchor=tk.W, pady=2)
        
        # Categories tab
        categories_frame = ttk.Frame(notebook, padding="10")
        notebook.add(categories_frame, text="Categories")
        
        for category, count in sorted(stats['categories'].items(), key=lambda x: x[1], reverse=True):
            frame = ttk.Frame(categories_frame)
            frame.pack(fill=tk.X, pady=2)
            ttk.Label(frame, text=category, width=15).pack(side=tk.LEFT)
            ttk.Label(frame, text=str(count)).pack(side=tk.LEFT)
        
        # Recent files tab
        recent_frame = ttk.Frame(notebook, padding="10")
        notebook.add(recent_frame, text="Recent Files")
        
        for file_info in stats['recent_files']:
            frame = ttk.Frame(recent_frame)
            frame.pack(fill=tk.X, pady=2)
            
            ttk.Label(frame, text=file_info['name'], width=30).pack(side=tk.LEFT)
            ttk.Label(frame, text=file_info['category']).pack(side=tk.LEFT)
            ttk.Label(frame, text=f"{file_info['size'] / 1024:.1f} KB").pack(side=tk.LEFT)
    
    def _find_duplicates(self):
        """Find and display duplicate files"""
        source_folder = self.source_folder.get()
        if not source_folder:
            messagebox.showerror("Error", "Please select a source folder")
            return
        
        if not Path(source_folder).exists():
            messagebox.showerror("Error", "Selected folder does not exist")
            return
        
        self._log_message("Searching for duplicate files...")
        self.status_var.set("Finding duplicates...")
        
        # Run in separate thread
        thread = threading.Thread(target=self._find_duplicates_thread, args=(source_folder,))
        thread.daemon = True
        thread.start()
    
    def _find_duplicates_thread(self, source_folder):
        """Thread for finding duplicates"""
        try:
            duplicates = self.organizer.find_duplicates(source_folder)
            self.root.after(0, self._display_duplicates, duplicates)
        except Exception as e:
            self.root.after(0, self._duplicates_error, str(e))
    
    def _display_duplicates(self, duplicates):
        """Display duplicate files"""
        self.status_var.set("Duplicate search complete")
        
        if not duplicates:
            self._log_message("No duplicate files found!")
            messagebox.showinfo("No Duplicates", "No duplicate files were found in the selected folder.")
            return
        
        self._log_message(f"Found {len(duplicates)} sets of duplicate files")
        
        # Create duplicates window
        dup_window = tk.Toplevel(self.root)
        dup_window.title("Duplicate Files")
        dup_window.geometry("700x500")
        
        text_widget = scrolledtext.ScrolledText(dup_window, wrap=tk.WORD)
        text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        for hash_value, files in duplicates.items():
            text_widget.insert(tk.END, f"Duplicate set ({len(files)} files):\n")
            for file_path in files:
                text_widget.insert(tk.END, f"  - {file_path}\n")
            text_widget.insert(tk.END, "\n")
        
        text_widget.config(state=tk.DISABLED)
    
    def _duplicates_error(self, error_message):
        """Handle duplicate search errors"""
        self.status_var.set("Duplicate search failed")
        self._log_message(f"ERROR finding duplicates: {error_message}")
        messagebox.showerror("Error", f"Duplicate search failed:\n{error_message}")
    
    def _clear_log(self):
        """Clear the log text area"""
        self.log_text.delete(1.0, tk.END)
    
    def _log_message(self, message):
        """Add message to log with timestamp"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted_message = f"[{timestamp}] {message}\n"
        
        self.log_text.insert(tk.END, formatted_message)
        self.log_text.see(tk.END)
        self.log_text.update()
    
    def run(self):
        """Start the GUI application"""
        self._log_message("Ultimate File Organizer started")
        self._log_message(f"Platform: {platform.system()} {platform.release()}")
        self._log_message("Ready to organize files!")
        self.root.mainloop()