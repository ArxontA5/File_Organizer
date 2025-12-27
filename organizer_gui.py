import tkinter as tk
from tkinter import filedialog, ttk, scrolledtext, messagebox
import os
import logging
from threading import Thread
from collections import defaultdict

# Import the refactored organizer logic
from organize import Organizer, OrganizerOptions, DEFAULT_LOG_FILE

class GuiHandler(logging.Handler):
    """A logging handler that directs logs to a tkinter Text widget."""
    def __init__(self, text_widget):
        super().__init__()
        # Simplified format for the GUI
        self.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
        self.text_widget = text_widget

    def emit(self, record):
        msg = self.format(record)
        def append():
            self.text_widget.configure(state='normal')
            self.text_widget.insert(tk.END, msg + '\n')
            self.text_widget.configure(state='disabled')
            self.text_widget.yview(tk.END)
        self.text_widget.after(0, append)

class OrganizerGUI(tk.Tk):
    """The main GUI for the file organizer."""
    def __init__(self):
        super().__init__()
        self.title("File Organizer")
        self.geometry("700x550")

        # --- Variables ---
        self.dir_path = tk.StringVar()
        self.log_file = tk.StringVar(value=DEFAULT_LOG_FILE)
        self.is_recursive = tk.BooleanVar()
        self.clean_empty = tk.BooleanVar()
        self.preview_summary = None # To store the summary from the preview

        # --- Main Layout ---
        main_frame = ttk.Frame(self, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        self._create_dir_widgets(main_frame)
        self._create_options_widgets(main_frame)
        self._create_action_widgets(main_frame)
        self._create_log_widgets(main_frame)

    def _create_dir_widgets(self, parent):
        dir_frame = ttk.LabelFrame(parent, text="Target Directory", padding="10")
        dir_frame.pack(fill=tk.X, pady=5)
        dir_entry = ttk.Entry(dir_frame, textvariable=self.dir_path)
        dir_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        browse_button = ttk.Button(dir_frame, text="Browse...", command=self.browse_directory)
        browse_button.pack(side=tk.LEFT)

    def _create_options_widgets(self, parent):
        options_frame = ttk.LabelFrame(parent, text="Options", padding="10")
        options_frame.pack(fill=tk.X, pady=5)

        chk_recursive = ttk.Checkbutton(options_frame, text="Include Subdirectories (Recursive)", variable=self.is_recursive)
        chk_recursive.grid(row=0, column=0, sticky="w", padx=5, pady=2)
        chk_clean_empty = ttk.Checkbutton(options_frame, text="Clean Empty Directories After Organizing", variable=self.clean_empty)
        chk_clean_empty.grid(row=1, column=0, sticky="w", padx=5, pady=2)

        log_label = ttk.Label(options_frame, text="Log File:")
        log_label.grid(row=2, column=0, sticky="w", padx=5, pady=5)
        log_entry = ttk.Entry(options_frame, textvariable=self.log_file)
        log_entry.grid(row=2, column=1, sticky="ew", padx=5, pady=5)
        options_frame.columnconfigure(1, weight=1)

    def _create_action_widgets(self, parent):
        self.action_frame = ttk.Frame(parent, padding="10")
        self.action_frame.pack(fill=tk.X, anchor="e")

        self.organize_button = ttk.Button(self.action_frame, text="Organize", command=self.run_organization_preview)
        self.organize_button.pack(side=tk.RIGHT, padx=5)
        self.undo_button = ttk.Button(self.action_frame, text="Undo", command=self.run_undo)
        self.undo_button.pack(side=tk.RIGHT)

    def _create_log_widgets(self, parent):
        log_frame = ttk.LabelFrame(parent, text="Logs", padding="10")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        self.log_text = scrolledtext.ScrolledText(log_frame, state='disabled', wrap=tk.WORD, height=10, bg="#f0f0f0")
        self.log_text.pack(fill=tk.BOTH, expand=True)

    def browse_directory(self):
        path = filedialog.askdirectory(initialdir=os.getcwd(), title="Select Directory")
        if path:
            self.dir_path.set(path)

    def get_options(self, is_dry_run=False):
        return OrganizerOptions(
            recursive=self.is_recursive.get(),
            interactive=False, # Interactive is a CLI-only feature
            dry_run=is_dry_run,
            clean_empty=self.clean_empty.get(),
            log_file=self.log_file.get()
        )

    def run_in_thread(self, target_func, *args):
        thread = Thread(target=target_func, args=args, daemon=True)
        thread.start()

    def clear_logs(self):
        self.log_text.configure(state='normal')
        self.log_text.delete(1.0, tk.END)
        self.log_text.configure(state='disabled')

    def run_organization_preview(self):
        path = self.dir_path.get()
        if not path:
            messagebox.showerror("Error", "Please select a directory to organize.")
            return
        
        self.clear_logs()
        
        # Always run with dry_run=True for the preview
        options = self.get_options(is_dry_run=True)
        organizer = Organizer(options, log_stream_handler=GuiHandler(self.log_text))
        
        # The backend's organize method needs to return the summary
        self.run_in_thread(self._generate_preview, organizer, path)

    def _generate_preview(self, organizer, path):
        """Worker function to get the preview summary."""
        summary = organizer.organize(path)
        self.after(0, self.show_preview_dialog, summary)

    def show_preview_dialog(self, summary):
        """Displays the preview results and asks for confirmation."""
        if not summary:
            messagebox.showinfo("Preview", "No files to organize or an error occurred. Check logs for details.")
            return

        # Format the summary into a readable string
        message = "Organization Preview:\n\n"
        if summary['creations']:
            message += "Directories to be created:\n"
            for folder in sorted(summary['creations']):
                message += f"  - {folder}\n"
            message += "\n"
        
        if summary['moves']:
            message += "Files to be moved:\n"
            for folder, count in sorted(summary['moves'].items()):
                message += f"  - {count} file(s) -> {folder}/\n"
            message += "\n"

        if summary['renames']:
            message += f"{summary['renames']} file(s) will be renamed due to duplication.\n\n"

        message += "Do you want to proceed with the organization?"

        if messagebox.askyesno("Confirm Organization", message):
            self.run_organization_for_real()

    def run_organization_for_real(self):
        """Runs the actual organization after user confirmation."""
        path = self.dir_path.get()
        self.clear_logs()
        
        # Run with dry_run=False
        options = self.get_options(is_dry_run=False)
        organizer = Organizer(options, log_stream_handler=GuiHandler(self.log_text))
        self.run_in_thread(organizer.organize, path)

    def run_undo(self):
        path = self.dir_path.get()
        if not path:
            messagebox.showerror("Error", "Please select a directory to undo.")
            return
            
        if not messagebox.askyesno("Confirm Undo", "Are you sure you want to undo the last organization in this directory?"):
            return

        self.clear_logs()
        options = self.get_options()
        organizer = Organizer(options, log_stream_handler=GuiHandler(self.log_text))
        self.run_in_thread(organizer.undo, path)

if __name__ == "__main__":
    app = OrganizerGUI()
    app.mainloop()