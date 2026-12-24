"""
Main window for Rama Hugging Face Downloader.
"""

import re
import sys
import time
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QFontDatabase, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from helpers import (
    APP_NAME,
    ORG_NAME,
    TOKEN_URL,
    human_size,
    human_time,
    valid_repo,
    resolve_token,
    nearest_existing_dir,
    DEFAULT_CHUNK_SIZE,
    DEFAULT_PARALLEL_FILES,
    MAX_RETRIES,
    RETRY_DELAY,
)
from download_worker import DownloadWorker
from api_workers import TokenCheckWorker, ModelSearchWorker, ModelInfoWorker
from settings_dialog import SettingsDialog
from search_results_dialog import SearchResultsDialog


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1100, 900)
        self.setMinimumSize(800, 600)

        self.settings = QSettings(ORG_NAME, APP_NAME)
        self.worker: DownloadWorker | None = None
        self.verify_worker: TokenCheckWorker | None = None
        self.search_worker: ModelSearchWorker | None = None
        self.info_worker: ModelInfoWorker | None = None

        self.download_history = self._load_download_history()
        self.total_downloaded = self.settings.value("total_downloaded", 0, int)
        self.dark_mode = self.settings.value("dark_mode", False, bool)

        self._build_ui()
        self._apply_theme()
        self._load_settings()
        self._setup_shortcuts()
        self._setup_menu_bar()
        self._update_preview()
        self._update_recent_downloads()

    def _build_ui(self):
        # Main container for app-shell layout
        self.main_container = QWidget()
        self.main_container.setObjectName("main_container")
        self.main_layout = QVBoxLayout(self.main_container)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)
        self.setCentralWidget(self.main_container)

        # Fixed top header bar
        header_widget = QWidget()
        header_widget.setObjectName("header_widget")
        header_widget.setFixedHeight(60)
        header_layout = QVBoxLayout(header_widget)
        header_layout.setContentsMargins(20, 10, 20, 10)
        header_layout.setSpacing(8)

        # Top row: title and buttons
        header_top = QHBoxLayout()
        header_top.setSpacing(8)

        title = QLabel("Rama Hugging Face Downloader")
        title.setObjectName("title")
        header_top.addWidget(title, 1)

        header_buttons = QHBoxLayout()
        header_buttons.setSpacing(8)
        self.theme_btn = QPushButton("☀️" if self.dark_mode else "🌙")
        self.theme_btn.clicked.connect(self._toggle_theme)
        self.theme_btn.setFixedWidth(50)
        settings_btn = QPushButton("Settings")
        settings_btn.clicked.connect(self._open_settings)
        header_buttons.addWidget(self.theme_btn)
        header_buttons.addWidget(settings_btn)
        header_top.addLayout(header_buttons)

        header_layout.addLayout(header_top)

        self.main_layout.addWidget(header_widget)

        # Main content area with sidebar
        content_split = QHBoxLayout()
        content_split.setContentsMargins(0, 0, 0, 0)
        content_split.setSpacing(0)

        # Left sidebar
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(240)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)

        # Sidebar header
        sidebar_header = QHBoxLayout()
        sidebar_header.setContentsMargins(16, 16, 16, 16)
        sidebar_label = QLabel("Workspace")
        sidebar_label.setObjectName("sidebar_label")
        sidebar_header.addWidget(sidebar_label, 1)
        sidebar_layout.addLayout(sidebar_header)

        # Workspace list
        self.workspace_list = QListWidget()
        self.workspace_list.setObjectName("workspace_list")
        self.workspace_list.addItem("Download")
        self.workspace_list.addItem("History")
        self.workspace_list.setCurrentRow(0)
        self.workspace_list.currentRowChanged.connect(self._on_workspace_changed)
        sidebar_layout.addWidget(self.workspace_list)

        content_split.addWidget(sidebar)

        # Main content area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        holder = QWidget()
        holder.setObjectName("holder")
        scroll.setWidget(holder)

        outer = QHBoxLayout(holder)
        outer.setContentsMargins(20, 10, 20, 20)
        outer.addStretch(1)

        page = QWidget()
        page.setObjectName("page")
        outer.addWidget(page, 1)
        outer.addStretch(1)

        root = QVBoxLayout(page)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(20)

        self.stacked_widget = QStackedWidget()
        root.addWidget(self.stacked_widget, 1)

        download_tab = QWidget()
        download_layout = QVBoxLayout(download_tab)
        download_layout.setContentsMargins(0, 0, 0, 0)
        download_layout.setSpacing(20)

        model_container = QVBoxLayout()
        model_container.setSpacing(16)

        model_title = QLabel("Model")
        model_title.setObjectName("section_title")
        model_container.addWidget(model_title)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setHorizontalSpacing(22)
        form.setVerticalSpacing(18)

        self.repo_edit = QLineEdit()
        self.repo_edit.setPlaceholderText("owner/model-name, e.g. Qwen/Qwen2.5-0.5B-Instruct")
        self.repo_edit.textChanged.connect(self._update_preview)
        self.repo_edit.textChanged.connect(self._on_repo_text_changed)

        repo_row = QHBoxLayout()
        repo_row.setSpacing(8)
        repo_row.addWidget(self.repo_edit, 1)
        self.search_btn = QPushButton("Search")
        self.search_btn.clicked.connect(self._search_models)
        repo_row.addWidget(self.search_btn)
        form.addRow("Repository:", repo_row)

        self.revision_edit = QLineEdit("main")
        self.revision_edit.setPlaceholderText("Branch, tag, or commit hash")

        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText(
            "Optional patterns, e.g. *.safetensors, *.json  (empty = all files)"
        )

        form.addRow("Revision:", self.revision_edit)
        form.addRow("File filter:", self.filter_edit)
        model_container.addLayout(form)
        download_layout.addLayout(model_container)

        info_container = QVBoxLayout()
        info_container.setSpacing(12)

        info_title = QLabel("Model Information")
        info_title.setObjectName("section_title")
        info_container.addWidget(info_title)

        self.info_label = QLabel("Enter a repository name to see model information.")
        self.info_label.setObjectName("muted")
        self.info_label.setWordWrap(True)
        info_container.addWidget(self.info_label)
        download_layout.addLayout(info_container)

        dest_container = QVBoxLayout()
        dest_container.setSpacing(12)

        dest_title = QLabel("Destination")
        dest_title.setObjectName("section_title")
        dest_container.addWidget(dest_title)

        row = QHBoxLayout()
        row.setSpacing(12)
        self.base_edit = QLineEdit(str(Path.home() / "hf_models"))
        self.base_edit.textChanged.connect(self._update_preview)
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._choose_folder)
        row.addWidget(self.base_edit, 1)
        row.addWidget(browse_btn)
        dest_container.addLayout(row)

        self.preview_label = QLabel()
        self.preview_label.setObjectName("muted")
        self.preview_label.setWordWrap(True)
        dest_container.addWidget(self.preview_label)
        download_layout.addLayout(dest_container)

        token_container = QVBoxLayout()
        token_container.setSpacing(12)

        token_title = QLabel("Access Token (optional)")
        token_title.setObjectName("section_title")
        token_container.addWidget(token_title)

        token_row = QHBoxLayout()
        token_row.setSpacing(12)
        self.token_edit = QLineEdit()
        self.token_edit.setPlaceholderText("hf_...  (needed for gated or private models)")
        self.token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.show_token_cb = QCheckBox("Show")
        self.show_token_cb.toggled.connect(self._toggle_token_visibility)
        self.verify_btn = QPushButton("Verify")
        self.verify_btn.clicked.connect(self._verify_token)
        self.token_btn = QPushButton("Get a token")
        self.token_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(TOKEN_URL)))
        token_row.addWidget(self.token_edit, 1)
        token_row.addWidget(self.show_token_cb)
        token_row.addWidget(self.verify_btn)
        token_row.addWidget(self.token_btn)
        token_container.addLayout(token_row)

        hint = QLabel(
            "Leave empty for public models. When empty, the HF_TOKEN environment "
            "variable or a token saved by `huggingface-cli login` is used "
            "automatically. A token typed here is not saved to disk."
        )
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        token_container.addWidget(hint)
        download_layout.addLayout(token_container)

        actions = QHBoxLayout()
        actions.setSpacing(14)
        self.download_btn = QPushButton("Download Model")
        self.download_btn.setObjectName("primary")
        self.download_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.download_btn.clicked.connect(self._start_download)
        self.pause_btn = QPushButton("Pause")
        self.pause_btn.setEnabled(False)
        self.pause_btn.clicked.connect(self._pause_download)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("danger")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._cancel_download)
        self.open_btn = QPushButton("Open Folder")
        self.open_btn.clicked.connect(self._open_folder)
        self.clear_log_btn = QPushButton("Clear Log")
        self.clear_log_btn.clicked.connect(lambda: self.log_view.clear())
        actions.addWidget(self.download_btn, 2)
        actions.addWidget(self.pause_btn, 1)
        actions.addWidget(self.cancel_btn, 1)
        actions.addWidget(self.open_btn, 1)
        actions.addWidget(self.clear_log_btn, 1)
        download_layout.addLayout(actions)

        progress_box = QVBoxLayout()
        progress_box.setSpacing(12)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        self.progress.setFormat("%p%")
        progress_box.addWidget(self.progress)

        stats_row = QHBoxLayout()
        self.status_label = QLabel("Ready.")
        self.status_label.setObjectName("stat")
        self.stats_label = QLabel("")
        self.stats_label.setObjectName("stat")
        self.stats_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        stats_row.addWidget(self.status_label, 1)
        stats_row.addWidget(self.stats_label, 1)
        progress_box.addLayout(stats_row)
        download_layout.addLayout(progress_box)

        log_container = QVBoxLayout()
        log_container.setSpacing(12)

        log_title = QLabel("Log")
        log_title.setObjectName("section_title")
        log_container.addWidget(log_title)

        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("log")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(5000)
        self.log_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.log_view.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.log_view.setMinimumHeight(200)
        self.log_view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        log_container.addWidget(self.log_view)
        download_layout.addLayout(log_container, 1)

        self.stacked_widget.addWidget(download_tab)

        history_tab = QWidget()
        history_layout = QVBoxLayout(history_tab)
        history_layout.setContentsMargins(0, 0, 0, 0)
        history_layout.setSpacing(20)

        stats_container = QVBoxLayout()
        stats_container.setSpacing(12)

        stats_title = QLabel("Statistics")
        stats_title.setObjectName("section_title")
        stats_container.addWidget(stats_title)

        self.total_downloaded_label = QLabel(f"Total downloaded: {human_size(self.total_downloaded)}")
        self.total_downloaded_label.setObjectName("stat")
        stats_container.addWidget(self.total_downloaded_label)
        history_layout.addLayout(stats_container)

        recent_container = QVBoxLayout()
        recent_container.setSpacing(12)

        recent_title = QLabel("Recent Downloads")
        recent_title.setObjectName("section_title")
        recent_container.addWidget(recent_title)

        self.recent_list = QListWidget()
        self.recent_list.setObjectName("recent_list")
        self.recent_list.itemDoubleClicked.connect(self._on_recent_item_double_clicked)
        recent_container.addWidget(self.recent_list)
        history_layout.addLayout(recent_container, 1)

        self.stacked_widget.addWidget(history_tab)

        content_split.addWidget(scroll, 1)

        self.main_layout.addLayout(content_split, 1)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

    def _apply_theme(self):
        if self.dark_mode:
            self.setStyleSheet(self._get_dark_theme())
        else:
            self.setStyleSheet(self._get_light_theme())

    def _get_dark_theme(self):
        return """
            QWidget { background: #1c1d22; color: #e6e6e6; font-size: 14px; border: none; }
            QLabel, QCheckBox { background: transparent; }
            QLabel#title { font-size: 20px; font-weight: 700; color: #ffffff; }
            QLabel#section_title { font-size: 16px; font-weight: 600; color: #ffcc4d; margin-top: 8px; }
            QLabel#muted { color: #8b8f9c; line-height: 150%; font-size: 12px; }
            QLabel#stat { color: #a7acba; font-family: monospace; }

            QWidget#main_container { background: #1c1d22; }
            QWidget#header_widget {
                background: #14151a; border-bottom: 1px solid #2a2d37;
            }
            QWidget#sidebar {
                background: #1c1d22; border-right: 1px solid #2a2d37;
            }
            QLabel#sidebar_label {
                color: #ffcc4d; font-weight: 600; font-size: 16px;
            }

            QListWidget#workspace_list {
                background: transparent; border: none;
            }
            QListWidget#workspace_list::item {
                padding: 12px 16px; color: #8b8f9c; border-radius: 6px; margin: 2px 8px;
            }
            QListWidget#workspace_list::item:hover {
                background: #2a2d37; color: #e6e6e6;
            }
            QListWidget#workspace_list::item:selected {
                background: #ffcc4d; color: #1a1a1a; font-weight: 600;
            }

            QScrollArea { border: none; background: transparent; }
            QWidget#holder { border: none; background: transparent; }
            QWidget#page { border: none; background: transparent; }

            QLineEdit, QPlainTextEdit {
                background: #14151a; border: none; border-radius: 10px;
                padding: 11px 14px; selection-background-color: #ffcc4d;
                selection-color: #111;
            }
            QLineEdit:focus, QPlainTextEdit:focus { border: none; }
            QPlainTextEdit#log { font-size: 12px; padding: 14px 16px; }

            QListWidget#recent_list {
                background: #14151a; border: none; border-radius: 10px;
                padding: 8px;
            }
            QListWidget#recent_list::item {
                padding: 8px; border-radius: 6px; margin-bottom: 4px;
            }
            QListWidget#recent_list::item:hover {
                background: #2a2d37;
            }
            QListWidget#recent_list::item:selected {
                background: #ffcc4d; color: #1a1a1a;
            }

            QPushButton {
                background: #2a2d37; border: none; border-radius: 10px;
                padding: 11px 20px; min-height: 22px;
            }
            QPushButton:hover { background: #343848; }
            QPushButton:pressed { background: #22242c; }
            QPushButton:disabled { color: #5d616e; }
            QPushButton#primary {
                background: #ffcc4d; color: #1a1a1a; border: none; font-weight: 700;
            }
            QPushButton#primary:hover { background: #ffd66b; }
            QPushButton#primary:disabled { background: #5a4e2a; color: #2a2a2a; }
            QPushButton#danger { background: #3a2328; border-color: #6b2f3a; }
            QPushButton#danger:hover { background: #4a2a32; }
            QPushButton#danger:disabled { background: #2a2025; }

            QCheckBox { spacing: 8px; }
            QCheckBox::indicator {
                width: 18px; height: 18px; border-radius: 5px;
                border: none; background: #14151a;
            }
            QCheckBox::indicator:checked { background: #ffcc4d; }

            QProgressBar {
                border: none; border-radius: 13px; background: #14151a;
                min-height: 26px; text-align: center; color: #e6e6e6;
            }
            QProgressBar::chunk {
                border-radius: 12px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                            stop:0 #ffcc4d, stop:1 #ff9d3c);
            }

            QStatusBar { color: #8b8f9c; }

            QMenuBar {
                background: #1c1d22; color: #e6e6e6; border-bottom: 1px solid #2a2d37;
            }
            QMenuBar::item {
                background: transparent; padding: 6px 12px;
            }
            QMenuBar::item:selected {
                background: #2a2d37;
            }
            QMenu {
                background: #1c1d22; color: #e6e6e6; border: 1px solid #2a2d37;
            }
            QMenu::item {
                padding: 8px 24px;
            }
            QMenu::item:selected {
                background: #ffcc4d; color: #1a1a1a;
            }

            QScrollBar:vertical {
                background: transparent; width: 18px; margin: 8px 4px 8px 4px;
            }
            QScrollBar::handle:vertical {
                background: #3f4456; border-radius: 5px; min-height: 56px;
            }
            QScrollBar::handle:vertical:hover { background: #ffcc4d; }
            QScrollBar::handle:vertical:pressed { background: #ff9d3c; }
            QScrollBar:horizontal {
                background: transparent; height: 18px; margin: 4px 8px 4px 8px;
            }
            QScrollBar::handle:horizontal {
                background: #3f4456; border-radius: 5px; min-width: 56px;
            }
            QScrollBar::handle:horizontal:hover { background: #ffcc4d; }
            QScrollBar::handle:horizontal:pressed { background: #ff9d3c; }
            QScrollBar::add-line, QScrollBar::sub-line {
                width: 0; height: 0; background: none; border: none;
            }
            QScrollBar::add-page, QScrollBar::sub-page { background: none; }
        """

    def _get_light_theme(self):
        return """
            QWidget { background: #ffffff; color: #333333; font-size: 14px; border: none; }
            QLabel, QCheckBox { background: transparent; }
            QLabel#title { font-size: 20px; font-weight: 700; color: #1a1a1a; }
            QLabel#section_title { font-size: 16px; font-weight: 600; color: #ff6b35; margin-top: 8px; }
            QLabel#muted { color: #666666; line-height: 150%; font-size: 12px; }
            QLabel#stat { color: #555555; font-family: monospace; }

            QWidget#main_container { background: #ffffff; }
            QWidget#header_widget {
                background: #f8f9fa; border-bottom: 1px solid #e0e0e0;
            }
            QWidget#sidebar {
                background: #ffffff; border-right: 1px solid #e0e0e0;
            }
            QLabel#sidebar_label {
                color: #ff6b35; font-weight: 600; font-size: 16px;
            }

            QListWidget#workspace_list {
                background: transparent; border: none;
            }
            QListWidget#workspace_list::item {
                padding: 12px 16px; color: #666666; border-radius: 6px; margin: 2px 8px;
            }
            QListWidget#workspace_list::item:hover {
                background: #e0e0e0; color: #333333;
            }
            QListWidget#workspace_list::item:selected {
                background: #ff6b35; color: #ffffff; font-weight: 600;
            }

            QScrollArea { border: none; background: transparent; }
            QWidget#holder { border: none; background: transparent; }
            QWidget#page { border: none; background: transparent; }

            QLineEdit, QPlainTextEdit {
                background: #ffffff; border: none; border-radius: 10px;
                padding: 11px 14px; selection-background-color: #ff6b35;
                selection-color: #ffffff;
            }
            QLineEdit:focus, QPlainTextEdit:focus { border: none; }
            QPlainTextEdit#log { font-size: 12px; padding: 14px 16px; }

            QListWidget#recent_list {
                background: #ffffff; border: none; border-radius: 10px;
                padding: 8px;
            }
            QListWidget#recent_list::item {
                padding: 8px; border-radius: 6px; margin-bottom: 4px;
            }
            QListWidget#recent_list::item:hover {
                background: #f0f0f0;
            }
            QListWidget#recent_list::item:selected {
                background: #ff6b35; color: #ffffff;
            }

            QPushButton {
                background: #f0f0f0; border: none; border-radius: 10px;
                padding: 11px 20px; min-height: 22px;
            }
            QPushButton:hover { background: #e0e0e0; }
            QPushButton:pressed { background: #d0d0d0; }
            QPushButton:disabled { color: #999999; }
            QPushButton#primary {
                background: #ff6b35; color: #ffffff; border: none; font-weight: 700;
            }
            QPushButton#primary:hover { background: #ff8555; }
            QPushButton#primary:disabled { background: #cc9980; color: #ffffff; }
            QPushButton#danger { background: #fff0f0; border-color: #ffcccc; }
            QPushButton#danger:hover { background: #ffe0e0; }
            QPushButton#danger:disabled { background: #f5f5f5; }

            QCheckBox { spacing: 8px; }
            QCheckBox::indicator {
                width: 18px; height: 18px; border-radius: 5px;
                border: none; background: #ffffff;
            }
            QCheckBox::indicator:checked { background: #ff6b35; }

            QProgressBar {
                border: none; border-radius: 13px; background: #f0f0f0;
                min-height: 26px; text-align: center; color: #333333;
            }
            QProgressBar::chunk {
                border-radius: 12px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                            stop:0 #ff6b35, stop:1 #ff8555);
            }

            QStatusBar { color: #666666; }

            QMenuBar {
                background: #ffffff; color: #333333; border-bottom: 1px solid #e0e0e0;
            }
            QMenuBar::item {
                background: transparent; padding: 6px 12px;
            }
            QMenuBar::item:selected {
                background: #f0f0f0;
            }
            QMenu {
                background: #ffffff; color: #333333; border: 1px solid #e0e0e0;
            }
            QMenu::item {
                padding: 8px 24px;
            }
            QMenu::item:selected {
                background: #ff6b35; color: #ffffff;
            }

            QScrollBar:vertical {
                background: transparent; width: 18px; margin: 8px 4px 8px 4px;
            }
            QScrollBar::handle:vertical {
                background: #c0c0c0; border-radius: 5px; min-height: 56px;
            }
            QScrollBar::handle:vertical:hover { background: #ff6b35; }
            QScrollBar::handle:vertical:pressed { background: #ff8555; }
            QScrollBar:horizontal {
                background: transparent; height: 18px; margin: 4px 8px 4px 8px;
            }
            QScrollBar::handle:horizontal {
                background: #c0c0c0; border-radius: 5px; min-width: 56px;
            }
            QScrollBar::handle:horizontal:hover { background: #ff6b35; }
            QScrollBar::handle:horizontal:pressed { background: #ff8555; }
            QScrollBar::add-line, QScrollBar::sub-line {
                width: 0; height: 0; background: none; border: none;
            }
            QScrollBar::add-page, QScrollBar::sub-page { background: none; }
        """

    def _toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self.settings.setValue("dark_mode", self.dark_mode)
        self.theme_btn.setText("🌙" if not self.dark_mode else "☀️")
        self._apply_theme()

    def _setup_shortcuts(self):
        download_shortcut = QShortcut(QKeySequence.StandardKey.Open, self)
        download_shortcut.activated.connect(self._start_download)

        cancel_shortcut = QShortcut(QKeySequence("Ctrl+C"), self)
        cancel_shortcut.activated.connect(self._cancel_download)

        settings_shortcut = QShortcut(QKeySequence.StandardKey.Preferences, self)
        settings_shortcut.activated.connect(self._open_settings)

        clear_log_shortcut = QShortcut(QKeySequence("Ctrl+L"), self)
        clear_log_shortcut.activated.connect(lambda: self.log_view.clear())

    def _setup_menu_bar(self):
        from PySide6.QtWidgets import QMenuBar, QMenu

        menu_bar = QMenuBar(self)
        self.setMenuBar(menu_bar)

        file_menu = QMenu("File", self)
        menu_bar.addMenu(file_menu)

        settings_action = file_menu.addAction("Settings")
        settings_action.triggered.connect(self._open_settings)

        exit_action = file_menu.addAction("Exit")
        exit_action.triggered.connect(self.close)

        view_menu = QMenu("View", self)
        menu_bar.addMenu(view_menu)

        theme_action = view_menu.addAction("Toggle Theme")
        theme_action.triggered.connect(self._toggle_theme)

        help_menu = QMenu("Help", self)
        menu_bar.addMenu(help_menu)

        about_action = help_menu.addAction("About")
        about_action.triggered.connect(self._show_about)

    def _show_about(self):
        QMessageBox.about(
            self,
            "About Rama Hugging Face Downloader",
            f"{APP_NAME}\n\nA PySide6 GUI for downloading Hugging Face models.\n\n"
            "Install:\n    pip install PySide6 huggingface_hub"
        )

    def _on_workspace_changed(self, index):
        self.stacked_widget.setCurrentIndex(index)

    def _open_settings(self):
        dialog = SettingsDialog(self, self.settings)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            dialog.save_settings()
            self._log("Settings updated.")

    def _log(self, text: str):
        stamp = time.strftime("%H:%M:%S")
        self.log_view.appendPlainText(f"[{stamp}] {text}")

    def _load_download_history(self) -> list:
        history = self.settings.value("download_history", [], list)
        return history if isinstance(history, list) else []

    def _save_download_history(self):
        self.settings.setValue("download_history", self.download_history[:50])

    def _add_to_history(self, repo_id: str, path: str, size: int):
        entry = {
            "repo": repo_id,
            "path": path,
            "size": size,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        self.download_history = [e for e in self.download_history if e["repo"] != repo_id]
        self.download_history.insert(0, entry)
        self._save_download_history()
        self._update_recent_downloads()

    def _get_settings_values(self):
        return {
            "chunk_size": self.settings.value("chunk_size", DEFAULT_CHUNK_SIZE, int),
            "parallel_files": self.settings.value("parallel_files", DEFAULT_PARALLEL_FILES, int),
            "max_retries": self.settings.value("max_retries", MAX_RETRIES, int),
            "retry_delay": self.settings.value("retry_delay", RETRY_DELAY, int),
        }

    def _base_dir(self) -> Path:
        return Path(self.base_edit.text().strip() or ".").expanduser()

    def _repo_local_dir(self) -> Path:
        repo = self.repo_edit.text().strip()
        folder = repo.replace("/", "--") if valid_repo(repo) else "model"
        return self._base_dir() / folder

    def _update_preview(self):
        self.preview_label.setText(f"Will save to: {self._repo_local_dir()}")

    def _choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(self, "Choose base folder", self.base_edit.text())
        if chosen:
            self.base_edit.setText(chosen)

    def _toggle_token_visibility(self, checked: bool):
        mode = QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        self.token_edit.setEchoMode(mode)

    def _on_repo_text_changed(self, text: str):
        if valid_repo(text.strip()):
            self._fetch_model_info(text.strip())

    def _search_models(self):
        query = self.repo_edit.text().strip()
        if not query:
            return
        token = resolve_token(self.token_edit.text())
        self.search_btn.setEnabled(False)
        self.search_btn.setText("Searching...")
        self.search_worker = ModelSearchWorker(query, token)
        self.search_worker.results.connect(self._on_search_results)
        self.search_worker.error.connect(self._on_search_error)
        self.search_worker.finished.connect(self._on_search_finished)
        self.search_worker.start()

    def _on_search_results(self, results: list):
        if results:
            dialog = SearchResultsDialog(results, self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                selected_repo = dialog.get_selected_repo()
                if selected_repo:
                    self.repo_edit.setText(selected_repo)

    def _on_search_error(self, error: str):
        QMessageBox.warning(self, "Search failed", error)

    def _on_search_finished(self):
        self.search_btn.setEnabled(True)
        self.search_btn.setText("Search")
        self.search_worker = None

    def _fetch_model_info(self, repo_id: str):
        if self.info_worker and self.info_worker.isRunning():
            self.info_worker.terminate()
        token = resolve_token(self.token_edit.text())
        self.info_worker = ModelInfoWorker(repo_id, token)
        self.info_worker.info.connect(self._on_model_info)
        self.info_worker.error.connect(self._on_model_info_error)
        self.info_worker.finished.connect(lambda: setattr(self, 'info_worker', None))
        self.info_worker.start()

    def _on_model_info(self, info: dict):
        tags_str = ", ".join(info["tags"][:5]) if info["tags"] else "None"
        if len(info["tags"]) > 5:
            tags_str += f" (+{len(info['tags']) - 5} more)"
        text = (
            f"<b>Author:</b> {info['author']}<br>"
            f"<b>Downloads:</b> {info['downloads']:,}<br>"
            f"<b>Likes:</b> {info['likes']:,}<br>"
            f"<b>Files:</b> {info['siblings']}<br>"
            f"<b>Total size:</b> {human_size(info['size'])}<br>"
            f"<b>Tags:</b> {tags_str}"
        )
        self.info_label.setText(text)

    def _on_model_info_error(self, error: str):
        self.info_label.setText("Could not fetch model information.")

    def _update_recent_downloads(self):
        self.recent_list.clear()
        for entry in self.download_history[:20]:
            item_text = f"{entry['repo']}\n{entry['timestamp']}\n{human_size(entry['size'])}"
            item = QListWidgetItem(item_text)
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self.recent_list.addItem(item)

    def _on_recent_item_double_clicked(self, item):
        entry = item.data(Qt.ItemDataRole.UserRole)
        self.repo_edit.setText(entry["repo"])
        self.base_edit.setText(str(Path(entry["path"]).parent))

    def _open_folder(self):
        target = nearest_existing_dir(self._repo_local_dir())
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    def _verify_token(self):
        token = resolve_token(self.token_edit.text())
        if not token:
            QMessageBox.information(
                self, "No token",
                "Enter a token first, set HF_TOKEN, or run `huggingface-cli login`.",
            )
            return
        self.verify_btn.setEnabled(False)
        self.verify_btn.setText("Checking...")
        self.verify_worker = TokenCheckWorker(token)
        self.verify_worker.ok.connect(
            lambda name: QMessageBox.information(self, "Token valid", f"Authenticated as: {name}")
        )
        self.verify_worker.error.connect(
            lambda msg: QMessageBox.warning(self, "Token check failed", msg)
        )
        self.verify_worker.finished.connect(self._on_verify_finished)
        self.verify_worker.start()

    def _on_verify_finished(self):
        self.verify_btn.setEnabled(not (self.worker and self.worker.isRunning()))
        self.verify_btn.setText("Verify")
        self.verify_worker = None

    def _start_download(self):
        repo = self.repo_edit.text().strip()
        if not valid_repo(repo):
            QMessageBox.warning(
                self, "Invalid repository",
                "Enter a repository like 'owner/model-name' or 'model-name'.",
            )
            return

        token = resolve_token(self.token_edit.text())
        revision = self.revision_edit.text().strip() or "main"
        patterns = [p.strip() for p in re.split(r"[,\s]+", self.filter_edit.text()) if p.strip()]

        settings_values = self._get_settings_values()

        self.progress.setValue(0)
        self.stats_label.setText("")
        self._set_busy(True)
        self._log(f"Starting download: {repo}")

        self.worker = DownloadWorker(
            repo, revision, self._base_dir(), self._repo_local_dir(), token, patterns,
            chunk_size=settings_values["chunk_size"],
            parallel_files=settings_values["parallel_files"],
            max_retries=settings_values["max_retries"],
            retry_delay=settings_values["retry_delay"],
        )
        self.worker.status.connect(self.status_label.setText)
        self.worker.log.connect(self._log)
        self.worker.progress.connect(self._on_progress)
        self.worker.succeeded.connect(self._on_success)
        self.worker.failed.connect(self._on_failure)
        self.worker.cancelled.connect(self._on_cancelled)
        self.worker.paused.connect(self._on_paused)
        self.worker.resumed.connect(self._on_resumed)
        self.worker.finished.connect(self._on_worker_finished)
        self.worker.start()

    def _cancel_download(self):
        if self.worker and self.worker.isRunning():
            self.status_label.setText("Cancelling...")
            self.worker.request_cancel()
            self.cancel_btn.setEnabled(False)
            self.pause_btn.setEnabled(False)

    def _pause_download(self):
        if self.worker and self.worker.isRunning():
            if self.pause_btn.text() == "Pause":
                self.worker.request_pause()
            else:
                self.worker.request_resume()

    def _on_paused(self):
        self.pause_btn.setText("Resume")
        self._log("Download paused.")

    def _on_resumed(self):
        self.pause_btn.setText("Pause")
        self._log("Download resumed.")

    def _set_busy(self, busy: bool):
        self.download_btn.setEnabled(not busy)
        self.cancel_btn.setEnabled(busy)
        self.pause_btn.setEnabled(busy)
        self.verify_btn.setEnabled(not busy and self.verify_worker is None)
        self.search_btn.setEnabled(not busy)
        for w in (self.repo_edit, self.revision_edit, self.filter_edit,
                  self.base_edit, self.token_edit):
            w.setEnabled(not busy)

    def _on_progress(self, done: int, total: int, speed: float, eta: float):
        if total:
            fraction = min(done / total, 1.0)
            self.progress.setValue(int(fraction * 1000))
            if eta > 0:
                eta_str = f"ETA {human_time(eta)}"
            else:
                eta_str = "ETA --"
            self.stats_label.setText(
                f"{human_size(done)} / {human_size(total)}"
                f"   |   {human_size(speed)}/s   |   {eta_str}"
            )
        else:
            self.stats_label.setText(f"{human_size(done)}   |   {human_size(speed)}/s")

    def _on_success(self, path: str, session_bytes: int, seconds: float):
        self.progress.setValue(1000)
        self.status_label.setText("Download complete.")
        self._log(f"Done. Model saved to: {path}")
        self.status_bar.showMessage(f"Saved to {path}")

        repo = self.repo_edit.text().strip()
        if session_bytes > 0:
            self.stats_label.setText(f"{human_size(session_bytes)} in {human_time(seconds)}")
            self.total_downloaded += session_bytes
            self.settings.setValue("total_downloaded", self.total_downloaded)
            self.total_downloaded_label.setText(f"Total downloaded: {human_size(self.total_downloaded)}")
            self._add_to_history(repo, path, session_bytes)
        else:
            self.stats_label.setText("Everything was already downloaded.")

    def _on_failure(self, message: str):
        self.status_label.setText("Download failed.")
        self._log(f"ERROR: {message}")
        self.status_bar.showMessage("Download failed")
        QMessageBox.critical(self, "Download failed", message)

    def _on_cancelled(self):
        self.status_label.setText("Download cancelled. Re-run to resume.")
        self._log("Download cancelled by user. Partial files are kept and resume next time.")
        self.status_bar.showMessage("Cancelled")

    def _on_worker_finished(self):
        self._set_busy(False)
        self.pause_btn.setText("Pause")
        self.worker = None

    def _load_settings(self):
        self.repo_edit.setText(self.settings.value("repo", "", str))
        self.revision_edit.setText(self.settings.value("revision", "main", str))
        self.filter_edit.setText(self.settings.value("filter", "", str))
        self.base_edit.setText(self.settings.value("base_dir", self.base_edit.text(), str))
        geometry = self.settings.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)

    def closeEvent(self, event):
        worker = self.worker
        if worker and worker.isRunning():
            answer = QMessageBox.question(
                self, "Download in progress",
                "A download is still running. Cancel it and exit?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            worker.request_cancel()
            self.status_label.setText("Stopping download...")

            deadline = time.monotonic() + 40
            while worker.isRunning() and time.monotonic() < deadline:
                worker.wait(100)
                QApplication.processEvents()
            if worker.isRunning():
                QMessageBox.information(
                    self, "Still stopping",
                    "The download is still shutting down (slow network). "
                    "Please try closing again in a moment.",
                )
                event.ignore()
                return

        if self.verify_worker and self.verify_worker.isRunning():
            self.verify_worker.wait(15000)

        self.settings.setValue("repo", self.repo_edit.text())
        self.settings.setValue("revision", self.revision_edit.text())
        self.settings.setValue("filter", self.filter_edit.text())
        self.settings.setValue("base_dir", self.base_edit.text())
        self.settings.setValue("geometry", self.saveGeometry())
        super().closeEvent(event)
