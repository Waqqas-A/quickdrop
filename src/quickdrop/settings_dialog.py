from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QVBoxLayout,
    QWidget,
)

from quickdrop.settings import ON_QUIT_CHOICES


class SettingsDialog(QDialog):
    """A small window with QuickDrop's options. It only collects choices.
    The main window decides what to do with them."""

    def __init__(
        self,
        parent: QWidget | None,
        on_quit_mode: str,
        always_on_top: bool,
        close_to_tray: bool,
        tray_available: bool,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("QuickDrop Settings")

        self.on_quit_combo = QComboBox()
        for label, value in ON_QUIT_CHOICES:
            self.on_quit_combo.addItem(label, value)  # value is stored as hidden data
        self.on_quit_combo.setCurrentIndex(max(self.on_quit_combo.findData(on_quit_mode), 0))

        self.on_top_box = QCheckBox("Keep the shelf above other windows")
        self.on_top_box.setChecked(always_on_top)

        self.tray_box = QCheckBox("Closing the window hides it to the tray")
        self.tray_box.setChecked(close_to_tray)
        self.tray_box.setEnabled(tray_available)
        if not tray_available:
            self.tray_box.setToolTip("No system tray was found on this desktop")

        form = QFormLayout()
        form.addRow("When QuickDrop quits:", self.on_quit_combo)
        form.addRow(self.on_top_box)
        form.addRow(self.tray_box)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    # The main window reads the choices through these.
    def on_quit_mode(self) -> str:
        return str(self.on_quit_combo.currentData())

    def always_on_top(self) -> bool:
        return self.on_top_box.isChecked()

    def close_to_tray(self) -> bool:
        return self.tray_box.isChecked()
