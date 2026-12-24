"""
Settings dialog for Rama Hugging Face Downloader.
"""

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from helpers import (
    DEFAULT_CHUNK_SIZE,
    DEFAULT_PARALLEL_FILES,
    MAX_RETRIES,
    RETRY_DELAY,
)


class SettingsDialog(QDialog):
    def __init__(self, parent=None, settings=None):
        super().__init__(parent)
        self.settings = settings or QSettings("HFTools", "HF Model Downloader")
        self.setWindowTitle("Settings")
        self.setMinimumWidth(500)
        self._build_ui()
        self._load_settings()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)

        download_group = QGroupBox("Download Settings")
        form = QFormLayout(download_group)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setHorizontalSpacing(15)
        form.setVerticalSpacing(12)

        self.chunk_size_spin = QSpinBox()
        self.chunk_size_spin.setRange(256 * 1024, 16 * 1024 * 1024)
        self.chunk_size_spin.setSingleStep(256 * 1024)
        self.chunk_size_spin.setSuffix(" bytes")

        self.parallel_files_spin = QSpinBox()
        self.parallel_files_spin.setRange(1, 16)
        self.parallel_files_spin.setSuffix(" file(s)")

        self.max_retries_spin = QSpinBox()
        self.max_retries_spin.setRange(0, 10)
        self.max_retries_spin.setSuffix(" retry(ies)")

        self.retry_delay_spin = QSpinBox()
        self.retry_delay_spin.setRange(1, 60)
        self.retry_delay_spin.setSuffix(" seconds")

        form.addRow("Chunk size:", self.chunk_size_spin)
        form.addRow("Parallel downloads:", self.parallel_files_spin)
        form.addRow("Max retries:", self.max_retries_spin)
        form.addRow("Retry delay:", self.retry_delay_spin)

        layout.addWidget(download_group)

        reset_btn = QPushButton("Reset to Defaults")
        reset_btn.clicked.connect(self._reset_to_defaults)
        layout.addWidget(reset_btn)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _load_settings(self):
        self.chunk_size_spin.setValue(
            self.settings.value("chunk_size", DEFAULT_CHUNK_SIZE, int)
        )
        self.parallel_files_spin.setValue(
            self.settings.value("parallel_files", DEFAULT_PARALLEL_FILES, int)
        )
        self.max_retries_spin.setValue(
            self.settings.value("max_retries", MAX_RETRIES, int)
        )
        self.retry_delay_spin.setValue(
            self.settings.value("retry_delay", RETRY_DELAY, int)
        )

    def save_settings(self):
        self.settings.setValue("chunk_size", self.chunk_size_spin.value())
        self.settings.setValue("parallel_files", self.parallel_files_spin.value())
        self.settings.setValue("max_retries", self.max_retries_spin.value())
        self.settings.setValue("retry_delay", self.retry_delay_spin.value())

    def _reset_to_defaults(self):
        self.chunk_size_spin.setValue(DEFAULT_CHUNK_SIZE)
        self.parallel_files_spin.setValue(DEFAULT_PARALLEL_FILES)
        self.max_retries_spin.setValue(MAX_RETRIES)
        self.retry_delay_spin.setValue(RETRY_DELAY)
