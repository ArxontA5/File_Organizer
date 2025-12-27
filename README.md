# Advanced File Organizer Script

This Python script helps you organize files in a given directory by moving them into subdirectories based on their file extensions. It is highly configurable and includes several failsafe features to ensure you have full control over the organization process. It can be run as a command-line tool or as a graphical user interface (GUI).

## Features

* **GUI and CLI:** Run with a user-friendly graphical interface or as a powerful command-line script.
* **Customizable Categorization:** Easily define your own file categories using an external `config.json` file.
* **Preview Mode:** See a summary of all planned changes before you commit to them.
* **Undo Functionality:** Revert the last organization task with a single command.
* **Logging:** All operations are logged to a file and displayed in the GUI.
* **Recursive Organizing:** Optionally organize files within subdirectories.
* **Duplicate Handling:** Automatically renames files with a timestamp if a duplicate is found.
* **Cleanup:** Option to automatically remove empty directories after organization.
* **Interactive Mode (CLI):** Confirm each file move individually when using the command-line interface.

## Prerequisites

* Python 3.6+
* A `config.json` file in the same directory as the script for customization.

## Setup

1. **Scripts:** Place `organize.py`, `organizer_gui.py`, and `config.json` in the same directory.
2. **Configuration:** Modify `config.json` to suit your needs.

### `config.json`

This file defines how files are categorized.

**Example `config.json`:**

```json
{
    "extension_map": {
        "Documents": [".pdf", ".doc", ".docx", ".txt"],
        "Images": [".jpg", ".jpeg", ".png", ".gif"],
        "Audio": [".mp3", ".wav"],
        "Videos": [".mp4", ".mov"],
        "Archives": [".zip", ".rar"]
    },
    "uncategorized_folder": "Other"
}
```

---

## Graphical User Interface (GUI)

The GUI provides a safe, user-friendly interface with a preview-first workflow.

### Running the GUI

To launch the graphical interface, run the `organizer_gui.py` script:

```bash
python organizer_gui.py
```

### GUI Usage

1. **Select Directory:** Click "Browse..." to choose the directory you want to organize.
2. **Set Options:** Check the boxes for the desired features (e.g., `Include Subdirectories`).
3. **Preview Changes:** Click the **Organize** button. This will not move any files. It will first scan the directory and show you a summary of the proposed changes.
4. **Confirm and Run:** A dialog box will appear with a minimal summary of the organization plan (e.g., "Move 15 files to Images/", "Create new directory 'Documents'"). If you agree, click "Yes" to proceed with the actual file operations.
5. **Undo:** If you need to revert the changes, simply click the **Undo** button.
6. **View Logs:** Core actions will be displayed in real-time in the "Logs" area at the bottom.

*(Imagine a screenshot of the GUI here)*

---

## Command-Line Interface (CLI)

For more advanced users or for automation, the CLI provides access to all features, including a dry-run mode that serves the same purpose as the GUI's preview.

### CLI Usage

* **Preview changes in a directory:**

    ```bash
    python organize.py /path/to/your/directory --dry-run
    ```

* **Organize a directory:**

    ```bash
    python organize.py /path/to/your/directory
    ```

* **Undo the last organization:**

    ```bash
    python organize.py --undo
    ```

### CLI Options

* `--dry-run`: Simulate changes and print a summary without moving files.
* `-r`, `--recursive`: Organize files in subdirectories.
* `-i`, `--interactive`: Prompt for confirmation before each move.
* `--clean-empty`: Remove empty subdirectories after organizing.
* `--log <filepath>`: Specify a path for the log file.
* `-v`, `--verbose`: Enable detailed debug logging.

## How the Undo Feature Works

When you run an organization task (from the GUI or CLI), the script generates a hidden file named `.undo_manifest.json` in the target directory. This file contains a record of all file movements. The **Undo** feature reads this manifest to revert the changes. The manifest is deleted after a successful undo operation.
