
import os
import shutil
import time
import argparse
import json
import logging
from collections import namedtuple, defaultdict
import sys # Import sys
import io # Import io

# --- Constants ---
CONFIG_FILE = 'config.json'
DEFAULT_LOG_FILE = 'organization.log'
UNDO_LOG_FILE = '.undo_manifest.json'

# --- Options tuple for passing settings ---
OrganizerOptions = namedtuple('OrganizerOptions', [
    'recursive', 'interactive', 'dry_run', 'clean_empty', 'log_file'
])


class Organizer:
    """Encapsulates the file organization logic."""

    def __init__(self, options, log_stream_handler=None):
        self.options = options
        self.log_stream_handler = log_stream_handler
        self._setup_logging()

    def _setup_logging(self, verbose=False):
        log_level = logging.DEBUG if verbose else logging.INFO
        for handler in logging.root.handlers[:]:
            logging.root.removeHandler(handler)
        
        # Always use utf-8 for FileHandler
        handlers = [logging.FileHandler(self.options.log_file, encoding='utf-8')]
        
        if self.log_stream_handler:
            # If a custom stream handler (like GUI's) is provided, use it
            handlers.append(self.log_stream_handler)
        else:
            # For CLI, wrap sys.stdout in an io.TextIOWrapper to force UTF-8
            # This is important for Windows where default encoding might be cp1252
            stdout_wrapper = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
            stream_handler = logging.StreamHandler(stdout_wrapper)
            handlers.append(stream_handler)

        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=handlers
        )
        if not os.path.exists(self.options.log_file):
            with open(self.options.log_file, 'w', encoding='utf-8'): # Ensure config file is created with utf-8
                pass

    def _load_config(self):
        if not os.path.exists(CONFIG_FILE):
            logging.error(f"Configuration file '{CONFIG_FILE}' not found.")
            return None, None
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f: # Read config with utf-8
                config = json.load(f)
            extension_map = {ext: folder for folder, exts in config.get('extension_map', {}).items() for ext in exts}
            uncategorized_folder = config.get('uncategorized_folder', 'Other')
            return extension_map, uncategorized_folder
        except json.JSONDecodeError:
            logging.error(f"Error decoding JSON from '{CONFIG_FILE}'.")
            return None, None

    def _get_confirmation(self, prompt):
        while True:
            response = input(f"{prompt} [y/n]: ").lower().strip()
            if response in ['y', 'yes']: return True
            if response in ['n', 'no']: return False

    def _clean_empty_dirs(self, path):
        logging.info("Scanning for empty directories to clean...")
        for dirpath, dirnames, filenames in os.walk(path, topdown=False):
            if os.path.samefile(dirpath, path): continue
            if not dirnames and not filenames:
                try:
                    logging.info(f"Removing empty directory: '{dirpath}'")
                    if not self.options.dry_run: os.rmdir(dirpath)
                except OSError as e:
                    logging.error(f"Error removing directory '{dirpath}': {e}")

    def organize(self, path):
        """
        Organizes files. If in dry run mode, it returns a summary of planned operations.
        """
        extension_map, uncategorized_folder = self._load_config()
        if extension_map is None: return None

        path = os.path.abspath(path)
        if not os.path.isdir(path):
            logging.error(f"Error: Directory '{path}' not found or is not a directory.")
            return None

        logging.info(f"Starting organization process for: '{path}'")
        if self.options.dry_run:
            logging.info("--- PREVIEW MODE (DRY RUN) ---")

        # For the summary
        summary = {
            "moves": defaultdict(int),
            "renames": 0,
            "creations": set()
        }
        undo_manifest = []

        files_to_process = []
        if self.options.recursive:
            for dirpath, _, filenames in os.walk(path):
                if os.path.basename(dirpath) in extension_map.values(): continue
                for f in filenames: files_to_process.append(os.path.join(dirpath, f))
        else:
            for item in os.listdir(path):
                item_path = os.path.join(path, item)
                if os.path.isfile(item_path): files_to_process.append(item_path)

        for source_path in files_to_process:
            if os.path.basename(source_path) in [os.path.basename(__file__), CONFIG_FILE, os.path.basename(self.options.log_file), UNDO_LOG_FILE]:
                continue
            
            file_name = os.path.basename(source_path)
            _, file_extension = os.path.splitext(file_name)
            target_folder_name = extension_map.get(file_extension.lower(), uncategorized_folder)
            base_path = os.path.dirname(source_path) if self.options.recursive else path
            target_folder_path = os.path.join(base_path, target_folder_name)

            if not os.path.exists(target_folder_path):
                summary["creations"].add(target_folder_name)
                logging.info(f"Directory '{target_folder_name}' will be created.")
                if not self.options.dry_run: os.makedirs(target_folder_path)

            destination_path = os.path.join(target_folder_path, file_name)
            
            if os.path.exists(destination_path):
                summary["renames"] += 1
                name, ext = os.path.splitext(file_name)
                timestamp = str(int(time.time()))
                new_name = f"{name}_{timestamp}{ext}"
                destination_path = os.path.join(target_folder_path, new_name)
                logging.warning(f"'{file_name}' will be renamed to '{new_name}'")

            summary["moves"][target_folder_name] += 1
            
            if self.options.interactive:
                if not self._get_confirmation(f"Move '{file_name}' to '{target_folder_name}/'?"):
                    logging.info(f"Skipping '{file_name}'.")
                    continue

            logging.info(f"Planning to move '{file_name}' to '{target_folder_name}/'")
            if not self.options.dry_run:
                try:
                    shutil.move(source_path, destination_path)
                    undo_manifest.append({"source": destination_path, "destination": source_path})
                except Exception as e:
                    logging.error(f"[ERROR] Could not move '{file_name}'. Reason: {e}")

        if not self.options.dry_run and undo_manifest:
            with open(os.path.join(path, UNDO_LOG_FILE), 'w', encoding='utf-8') as f: # Write manifest with utf-8
                json.dump(undo_manifest, f, indent=4)
            logging.info(f"Undo manifest saved to '{UNDO_LOG_FILE}'.")

        if self.options.clean_empty: self._clean_empty_dirs(path)
        
        logging.info("Organization process finished.")

        # Convert set to list for JSON serialization if this summary were to be serialized directly
        # However, for GUI usage, a set is fine.
        summary["creations"] = list(summary["creations"])
        return summary


    def undo(self, path):
        undo_log_path = os.path.join(path, UNDO_LOG_FILE)
        if not os.path.exists(undo_log_path):
            logging.error(f"Undo manifest '{undo_log_path}' not found. Cannot undo.")
            return

        logging.info("--- Starting UNDO operation ---")
        with open(undo_log_path, 'r', encoding='utf-8') as f: # Read manifest with utf-8
            try: manifest = json.load(f)
            except json.JSONDecodeError:
                logging.error(f"Error reading undo manifest. It may be corrupted.")
                return

        for move in reversed(manifest):
            source, destination = move.get("source"), move.get("destination")
            if not source or not destination:
                logging.warning("Skipping invalid entry in manifest.")
                continue

            if os.path.exists(source):
                logging.info(f"Moving '{os.path.basename(source)}' back to '{os.path.dirname(destination)}/'")
                try:
                    dest_dir = os.path.dirname(destination)
                    if not os.path.exists(dest_dir): os.makedirs(dest_dir)
                    shutil.move(source, destination)
                except Exception as e:
                    logging.error(f"[ERROR] Could not undo move for '{source}'. Reason: {e}")
            else:
                logging.warning(f"File '{source}' not found. Cannot undo this move.")
                
        os.remove(undo_log_path)
        logging.info("UNDO operation complete. Removed manifest file.")


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Organize files in a directory by extension.")
    
    group = parser.add_mutually_exclusive_group()
    group.add_argument("directory", nargs="?", default=".", help="The directory to organize.")
    group.add_argument("--undo", action="store_true", help="Revert the last organization.")

    parser.add_argument("-r", "--recursive", action="store_true", help="Organize files recursively.")
    parser.add_argument("-i", "--interactive", action="store_true", help="Prompt for each file move.")
    parser.add_argument("--dry-run", action="store_true", help="Simulate changes without moving files.")
    parser.add_argument("--log", default=DEFAULT_LOG_FILE, help=f"Path to the log file.")
    parser.add_argument("--clean-empty", action="store_true", help="Remove empty subdirectories after organizing.")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable detailed (DEBUG) logging.")
    
    args = parser.parse_args()
    target_path = args.directory

    options = OrganizerOptions(
        recursive=args.recursive,
        interactive=args.interactive,
        dry_run=args.dry_run,
        clean_empty=args.clean_empty,
        log_file=args.log
    )
    
    organizer = Organizer(options)
    organizer._setup_logging(args.verbose)

    if args.undo:
        organizer.undo(target_path)
    else:
        summary = organizer.organize(target_path)
        if summary:
            print("\n--- Organization Process Preview ---")
            if summary['creations']:
                print("Directories to be created:")
                for folder in sorted(summary['creations']): print(f"  - {folder}")
            if summary['moves']:
                print("Files to be moved:")
                for folder, count in sorted(summary['moves'].items()): print(f"  - {count} file(s) -> {folder}/")
            if summary['renames']:
                print(f"{summary['renames']} file(s) will be renamed.")
            print("\nRun without --dry-run to apply these changes.")

if __name__ == "__main__":
    main()
