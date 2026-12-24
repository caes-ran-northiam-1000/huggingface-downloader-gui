#!/usr/bin/env python3
"""
Rama Hugging Face Downloader - a PySide6 GUI for downloading Hugging Face models.

Requires Python 3.9+.

Install:
    pip install PySide6 huggingface_hub

Run:
    python main.py
"""

import sys

from PySide6.QtWidgets import QApplication

from main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
