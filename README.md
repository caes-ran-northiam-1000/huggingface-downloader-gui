# Hugging Face Model Downloader GUI

A PySide6 desktop application for downloading Hugging Face models and datasets. Features a tabbed interface with download management, history tracking, model search, and configurable settings.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Usage](#usage)
- [Project Structure](#project-structure)
- [Architecture](#architecture)
- [Refactoring](#refactoring)
- [Keyboard Shortcuts](#keyboard-shortcuts)
- [License](#license)
- [Contributing](#contributing)

## Overview

Hugging Face Model Downloader GUI is a desktop application that provides a user-friendly interface for downloading models and datasets from the Hugging Face Hub. It supports parallel downloads, resume capability, and comprehensive download history tracking.

### Key Characteristics

- **PySide6 GUI**: Modern Qt-based desktop interface
- **Multi-threaded**: Background downloads with progress tracking
- **Parallel downloads**: Configurable concurrent download threads
- **Resume support**: Ability to resume interrupted downloads
- **History tracking**: Comprehensive download history and statistics
- **Model search**: Search Hugging Face Hub for models
- **Dark/Light themes**: Custom CSS theme support

## Features

### Download Management

- **Parallel downloads**: Download multiple files simultaneously
- **Resume capability**: Resume interrupted downloads
- **Progress tracking**: Real-time progress bars and speed indicators
- **Chunked downloads**: Configurable chunk size for optimal performance
- **Retry logic**: Automatic retry on failure with configurable attempts

### Model & Dataset Discovery

- **Model search**: Search Hugging Face Hub for models
- **Model info**: View model metadata and file listings
- **Token validation**: Validate Hugging Face access tokens
- **Repo type support**: Models and datasets

### History & Statistics

- **Download history**: Track all downloads with timestamps
- **Statistics**: Total downloaded size, file count, success rate
- **History tab**: View and manage download history

### User Interface

- **Tabbed interface**: Separate Download and History tabs
- **Dark/Light themes**: Professional theme support
- **Configurable settings**: Adjust chunk size, parallel downloads, retries
- **Keyboard shortcuts**: Quick access to common actions

## Prerequisites

- **Python**: 3.10 or higher
- **PySide6**: 6.6 or higher
- **huggingface_hub**: 0.25 or higher

## Installation

### From Source

```bash
cd huggingface_downloader_gui
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m huggingface_downloader_gui
```

### Requirements

```txt
PySide6>=6.6
huggingface_hub>=0.25
tqdm
```

## Quick Start

### Launch the Application

```bash
python -m huggingface_downloader_gui
```

### Download a Model

1. Enter the repository ID (e.g., `meta-llama/Llama-2-7b`)
2. Select repo type (Model or Dataset)
3. (Optional) Enter revision (default: main)
4. (Optional) Enter access token for gated models
5. Click "List Files" to see available files
6. Select files to download
7. Choose output directory
8. Click "Start Download"

### Configure Settings

1. Click "Settings" or press Ctrl+, (Cmd+, on Mac)
2. Adjust:
   - Chunk size (default: 10 MB)
   - Parallel downloads (default: 4)
   - Retry attempts (default: 3)
   - Retry delay (default: 5 seconds)
3. Click "Apply" or "Reset to Defaults"

## Usage

### Download Tab

- **Repository ID**: Enter Hugging Face repo ID (e.g., `org/model-name`)
- **Repo Type**: Choose between Model or Dataset
- **Revision**: Specify branch/tag (default: main)
- **Access Token**: Optional token for gated/private repos
- **List Files**: Browse available files in the repository
- **Output Directory**: Choose where to save downloaded files
- **Start Download**: Begin downloading selected files

### History Tab

- **View History**: See all past downloads
- **Statistics**: View total downloaded size and file count
- **Clear History**: Remove download history (does not delete files)

### Settings Dialog

- **Chunk Size**: Size of download chunks (affects memory and speed)
- **Parallel Downloads**: Number of concurrent downloads
- **Retry Attempts**: Number of retry attempts on failure
- **Retry Delay**: Delay between retry attempts (seconds)

## Project Structure

```
huggingface_downloader_gui/
├── __init__.py              # Package initialization
├── main.py                  # Application entry point
├── helpers.py               # Utility functions and constants
├── download_worker.py       # Download worker thread
├── api_workers.py           # API interaction workers
├── settings_dialog.py       # Settings configuration dialog
├── main_window.py           # Main GUI window
└── REFACTORING_SUMMARY.md   # Refactoring documentation
```

### Module Breakdown

| Module | Purpose |
|--------|---------|
| `__init__.py` | Package initialization, version info |
| `main.py` | Application entry point, minimal boilerplate |
| `helpers.py` | Utility functions, constants, custom exceptions |
| `download_worker.py` | Background download thread with retry logic |
| `api_workers.py` | API interaction (token check, model search, model info) |
| `settings_dialog.py` | Settings configuration dialog |
| `main_window.py` | Main GUI with tabbed interface |

## Architecture

### Refactoring History

The original monolithic `main.py` (1414 lines) has been split into focused modules:

1. **helpers.py** (100 lines): Utilities, constants, exceptions
2. **download_worker.py** (290 lines): Download worker with retry logic
3. **api_workers.py** (77 lines): API interaction workers
4. **settings_dialog.py** (96 lines): Settings dialog
5. **main_window.py** (851 lines): Main GUI
6. **main.py** (30 lines): Entry point
7. **__init__.py** (16 lines): Package init

### Threading Model

- **API Workers**: Use QThread for non-blocking API calls
- **Download Worker**: Runs in background thread
- **Progress Updates**: Thread-safe via Qt signals
- **Queue-based**: Queue for thread-safe communication

### Error Handling

- Custom exceptions: `DownloadCancelled`, `UserFacingError`
- Friendly error messages with hints
- HTTP 401/403/404 specific guidance
- Automatic retry with configurable attempts

## Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl+O` / `Cmd+O` | Start download |
| `Ctrl+C` | Cancel download |
| `Ctrl+,` / `Cmd+,` | Open settings |
| `Ctrl+L` | Clear log |

## License

[Add license information here]

## Contributing

Contributions are welcome! The refactored modular structure makes it easy to add new features.

### Getting Started

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Test the application
5. Commit your changes (`git commit -m 'Add amazing feature'`)
6. Push to the branch (`git push origin feature/amazing-feature`)
7. Open a Pull Request

### Code Style

- Follow the existing modular structure
- Add type hints to new functions
- Update documentation as needed
- Add tests for new features

### Future Improvement Opportunities

1. Extract Theme CSS to separate files
2. Add unit tests for utility functions and worker classes
3. Support loading settings from config file
4. Add download queue for multiple batches
5. Add per-file progress indicators in log
6. Add cancellation support to API workers
7. Improve error handling with retry strategies
8. Add proper logging framework
9. Add i18n support for multiple languages
10. Add model comparison feature
