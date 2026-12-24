"""
Search results dialog for Rama Hugging Face Downloader.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


class SearchResultsDialog(QDialog):
    def __init__(self, results: list, parent=None):
        super().__init__(parent)
        self.results = results
        self.selected_repo = None
        self.setWindowTitle("Search Results")
        self.setMinimumWidth(700)
        self.setMinimumHeight(400)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)

        if not self.results:
            no_results = QLabel("No results found.")
            no_results.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(no_results)
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
            buttons.rejected.connect(self.reject)
            layout.addWidget(buttons)
            return

        info_label = QLabel(f"Found {len(self.results)} model(s). Double-click to select.")
        info_label.setObjectName("muted")
        layout.addWidget(info_label)

        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["Model ID", "Author", "Downloads"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.itemDoubleClicked.connect(self._on_item_double_clicked)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)

        for row, result in enumerate(self.results):
            self.table.insertRow(row)

            model_id_item = QTableWidgetItem(result["id"])
            model_id_item.setData(Qt.ItemDataRole.UserRole, result["id"])
            self.table.setItem(row, 0, model_id_item)

            author_item = QTableWidgetItem(result["author"] or "Unknown")
            self.table.setItem(row, 1, author_item)

            downloads_item = QTableWidgetItem(f"{result['downloads']:,}")
            downloads_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, 2, downloads_item)

        layout.addWidget(self.table)

        button_layout = QVBoxLayout()
        select_btn = QPushButton("Select")
        select_btn.setObjectName("primary")
        select_btn.clicked.connect(self._on_select_clicked)
        button_layout.addWidget(select_btn)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        buttons.rejected.connect(self.reject)
        button_layout.addWidget(buttons)

        layout.addLayout(button_layout)

    def _on_item_double_clicked(self, item):
        self.selected_repo = item.data(Qt.ItemDataRole.UserRole)
        self.accept()

    def _on_select_clicked(self):
        selected_items = self.table.selectedItems()
        if selected_items:
            self.selected_repo = selected_items[0].data(Qt.ItemDataRole.UserRole)
            self.accept()

    def get_selected_repo(self):
        return self.selected_repo
