from pathlib import Path

from PySide6.QtCore import QEvent, QLocale, QPoint, QSortFilterProxyModel, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QGuiApplication,
    QHideEvent,
    QKeySequence,
    QShortcut,
    QShowEvent,
    QUndoStack,
)
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from quickdrop import __version__, actions, storage, window_control
from quickdrop.commands import RemoveItemsCommand
from quickdrop.mime_utils import paths_from_mime
from quickdrop.settings import Settings
from quickdrop.settings_dialog import SettingsDialog
from quickdrop.shelf_model import ShelfModel
from quickdrop.shelf_view import ShelfView
from quickdrop.tray import TrayIcon


class MainWindow(QMainWindow):
    """The QuickDrop shelf window."""

    def __init__(self) -> None:

        super().__init__()

        self._quitting = False
        self._tray_hint_shown = False
        self.tray: TrayIcon | None = None

        self.setWindowTitle("QuickDrop")
        self.resize(340, 440)

        self.settings = Settings()
        geometry = self.settings.window_geometry()
        if geometry is not None:
            self.restoreGeometry(geometry)

        # The model holds the data, the view displays it.

        self.model = ShelfModel(self)
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterRole(ShelfModel.PathRole)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.view = ShelfView()
        self.view.setModel(self.proxy)

        # Bring back the shelf from the last session.
        self.shelf_file = storage.default_shelf_file()
        self.model.set_entries(storage.load_entries(self.shelf_file))

        self.view.paths_dropped.connect(self.add_paths_to_shelf)
        self.view.doubleClicked.connect(self.open_selected)
        self.view.customContextMenuRequested.connect(self.show_context_menu)

        self.undo_stack = QUndoStack(self)
        self.undo_stack.setUndoLimit(50)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Filter by name or path…")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.textChanged.connect(self.on_search_changed)

        self._create_actions()

        add_button = QPushButton("Add files…")
        add_button.clicked.connect(self.add_files_dialog)

        clear_button = QPushButton("Clear shelf")
        clear_button.setToolTip("Remove all items except pinned ones")
        clear_button.clicked.connect(self.clear_action.trigger)

        buttons = QHBoxLayout()
        buttons.addWidget(add_button)
        buttons.addWidget(clear_button)

        layout = QVBoxLayout()
        layout.addWidget(self.search_box)
        layout.addWidget(self.view)
        layout.addLayout(buttons)

        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

        # Names that screen readers announce, and a sensible Tab order.
        self.view.setAccessibleName("Shelf items")
        self.search_box.setAccessibleName("Filter shelf")
        add_button.setToolTip("Choose files to add to the shelf (Ctrl+O)")
        QWidget.setTabOrder(self.search_box, self.view)
        QWidget.setTabOrder(self.view, add_button)
        QWidget.setTabOrder(add_button, clear_button)

        # Ctrl+O opens the file picker, like the Add files button.
        open_dialog_shortcut = QShortcut(QKeySequence.StandardKey.Open, self)
        open_dialog_shortcut.activated.connect(self.add_files_dialog)

        # Ctrl+V pastes files copied from a file manager.
        paste_shortcut = QShortcut(QKeySequence.StandardKey.Paste, self)
        paste_shortcut.activated.connect(self.paste_from_clipboard)

        # Esc inside the filter box: first press clears it, second returns to the list.
        escape_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self.search_box)
        escape_shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
        escape_shortcut.activated.connect(self.search_escape)

        # Keep actions enabled/disabled to match the selection and the list.
        self.view.selectionModel().selectionChanged.connect(self.update_actions)
        self.model.rowsInserted.connect(self.update_actions)
        self.model.rowsRemoved.connect(self.update_actions)
        self.model.modelReset.connect(self.update_actions)
        self.model.dataChanged.connect(self.update_actions)
        self.update_actions()

        # Status line: item count, pinned, total size and missing files.
        self.info_label = QLabel()
        self.statusBar().addPermanentWidget(self.info_label)
        self.model.rowsInserted.connect(self.update_info)
        self.model.rowsRemoved.connect(self.update_info)
        self.model.modelReset.connect(self.update_info)
        self.model.dataChanged.connect(self.update_info)
        self.update_info()

        # Re-check the disk every 2 seconds for moved or deleted files.
        self.missing_timer = QTimer(self)
        self.missing_timer.setInterval(2000)
        self.missing_timer.timeout.connect(self.model.refresh_missing)
        self.missing_timer.start()

        # Save shortly after any change. Each new change restarts the 0.5 s wait,
        # so a burst of changes (such as dropping 20 files) causes only one save.
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(500)
        self.save_timer.timeout.connect(self.save_shelf)
        for signal in (
            self.model.rowsInserted,
            self.model.rowsRemoved,
            self.model.modelReset,
            self.model.dataChanged,
        ):
            signal.connect(self.schedule_save)

        # System tray: only if the desktop has one.
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = TrayIcon(
                [
                    self.clear_action,
                    self.on_top_action,
                    self.settings_action,
                    self.about_action,
                ],
                self.quit_action,
                parent=self,
            )
            self.tray.toggle_requested.connect(self.toggle_visibility)
            self.tray.show()
        # With a tray, hiding the window must not end the program.
        QApplication.setQuitOnLastWindowClosed(self.tray is None)

        self.statusBar().showMessage("Drop files here, or press Ctrl+V to paste")
        self.view.setFocus()

    # --- Actions ------------------------------------------------------

    def _create_actions(self) -> None:
        """Create each action once; menus, shortcuts and buttons all reuse them."""
        self.open_action = QAction("Open", self)
        self.open_action.setShortcuts(
            [QKeySequence(Qt.Key.Key_Return), QKeySequence(Qt.Key.Key_Enter)]
        )

        # Enter opens the selection only while the list has focus, so pressing
        # Enter in the filter box doesn't open files by accident.
        self.open_action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        self.view.addAction(self.open_action)

        self.open_action.triggered.connect(self.open_selected)

        self.copy_path_action = QAction("Copy path", self)
        self.copy_path_action.setShortcut(QKeySequence.StandardKey.Copy)
        self.copy_path_action.triggered.connect(self.copy_selected_paths)

        self.show_folder_action = QAction("Show in file manager", self)
        self.show_folder_action.setShortcut(QKeySequence("Ctrl+Shift+O"))
        self.show_folder_action.triggered.connect(self.show_selected_in_folder)

        self.pin_action = QAction("Pin to shelf", self)
        self.pin_action.setShortcut(QKeySequence("Ctrl+P"))
        self.pin_action.triggered.connect(self.toggle_pin_selected)

        self.remove_action = QAction("Remove from shelf", self)
        self.remove_action.setShortcut(QKeySequence.StandardKey.Delete)
        self.remove_action.triggered.connect(self.remove_selected)

        self.remove_missing_action = QAction("Remove missing items", self)
        self.remove_missing_action.triggered.connect(self.remove_missing_items)

        self.clear_action = QAction("Clear shelf", self)
        self.clear_action.setShortcut(QKeySequence("Ctrl+L"))
        self.clear_action.triggered.connect(self.clear_shelf)

        # The stack builds Undo/Redo actions that update their own text and state.
        self.undo_action = self.undo_stack.createUndoAction(self, "Undo")
        self.undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        self.redo_action = self.undo_stack.createRedoAction(self, "Redo")
        self.redo_action.setShortcut(QKeySequence.StandardKey.Redo)

        self.on_top_action = QAction("Always on top", self)
        self.on_top_action.setCheckable(True)
        self.on_top_action.setShortcut(QKeySequence("Ctrl+T"))
        self.on_top_action.setChecked(self.settings.always_on_top())
        self.on_top_action.toggled.connect(self.set_always_on_top)

        self.close_to_tray_action = QAction("Close button hides to tray", self)
        self.close_to_tray_action.setCheckable(True)
        self.close_to_tray_action.setChecked(self.settings.close_to_tray())
        self.close_to_tray_action.toggled.connect(self.settings.set_close_to_tray)

        self.quit_action = QAction("Quit QuickDrop", self)
        self.quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        self.quit_action.triggered.connect(self.quit_app)

        self.settings_action = QAction("Settings…", self)
        self.settings_action.setShortcut(QKeySequence.StandardKey.Preferences)
        self.settings_action.triggered.connect(self.open_settings)

        self.find_action = QAction("Filter…", self)
        self.find_action.setShortcut(QKeySequence.StandardKey.Find)
        self.find_action.triggered.connect(self.focus_search)

        self.about_action = QAction("About QuickDrop", self)
        self.about_action.setShortcut(QKeySequence.StandardKey.HelpContents)
        self.about_action.triggered.connect(self.show_about)

        # An action's shortcut only works if it is attached to a widget.
        for action in (
            self.open_action,
            self.copy_path_action,
            self.show_folder_action,
            self.pin_action,
            self.remove_action,
            self.remove_missing_action,
            self.clear_action,
            self.undo_action,
            self.redo_action,
            self.on_top_action,
            self.settings_action,
            self.find_action,
            self.quit_action,
            self.about_action,
        ):
            self.addAction(action)

    def update_actions(self) -> None:
        """Grey out actions that can't do anything right now."""
        rows = self.selected_rows()
        has_selection = bool(rows)

        for action in (
            self.open_action,
            self.copy_path_action,
            self.show_folder_action,
            self.pin_action,
            self.remove_action,
        ):
            action.setEnabled(has_selection)

        # The pin action flips between "Pin" and "Unpin" depending on the selection.
        all_pinned = has_selection and all(self.model.is_pinned(r) for r in rows)
        self.pin_action.setText("Unpin" if all_pinned else "Pin to shelf")

        self.remove_missing_action.setEnabled(self.model.removable_missing_count() > 0)
        self.clear_action.setEnabled(self.model.unpinned_count() > 0)

    def update_info(self) -> None:
        """Refresh the status bar summary and the list's empty-state message."""
        count = self.model.rowCount()
        shown = self.proxy.rowCount()

        if count == 0:
            text = "Shelf is empty"
            hint = "Drop files here\n\nor press Ctrl+V to paste,\nor use “Add files…”"
        else:
            size = QLocale().formattedDataSize(self.model.total_size())
            if shown != count:
                text = f"{shown} of {count} item(s) shown"
            else:
                text = f"{count} item(s)"
            pinned = self.model.pinned_count()
            if pinned:
                text += f" · {pinned} pinned"
            text += f" · {size}"
            missing = self.model.missing_count()
            if missing:
                text += f" · {missing} missing"
            hint = ""
            if shown == 0:
                hint = f"No items match “{self.search_box.text().strip()}”"

        self.info_label.setText(text)
        self.view.set_empty_text(hint)
        if self.tray is not None:
            self.tray.setToolTip(f"QuickDrop · {text}")

    def on_search_changed(self, text: str) -> None:
        self.proxy.setFilterFixedString(text.strip())
        self.update_info()
        self.update_actions()

    def focus_search(self) -> None:
        self.search_box.setFocus()
        self.search_box.selectAll()

    def search_escape(self) -> None:
        if self.search_box.text():
            self.search_box.clear()  # this triggers on_search_changed
        else:
            self.view.setFocus()

    def changeEvent(self, event: QEvent) -> None:
        """Re-check files right away when the user comes back to the window."""
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self.model.refresh_missing()
        super().changeEvent(event)

    def set_always_on_top(self, on: bool) -> None:
        self.settings.set_always_on_top(on)
        result = window_control.set_always_on_top(self, on)
        if result == "unsupported":
            self.notify("Always on top isn't supported here. Use the title bar menu.")
        else:
            self.notify("Always on top: " + ("on" if on else "off"))

    def apply_startup_state(self) -> None:
        """Called once after show(): re-apply always-on-top from the saved setting."""
        if self.on_top_action.isChecked():
            # Wait a moment so the window manager has registered the window.
            QTimer.singleShot(300, lambda: window_control.set_always_on_top(self, True))

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.tray is not None and self.settings.close_to_tray() and not self._quitting:
            event.ignore()  # cancel the close, just hide instead
            self.hide()
            if not self._tray_hint_shown:
                self._tray_hint_shown = True
                self.tray.showMessage(
                    "QuickDrop",
                    "Still running in the tray. Right-click the icon to quit.",
                    QSystemTrayIcon.MessageIcon.Information,
                    5000,
                )
            return
        # The normal case: closing the window quits the app.
        self.quit_app()
        event.accept()

    def quit_app(self) -> None:
        """Really end the program (as opposed to hiding the window)."""
        self._quitting = True

        self.save_timer.stop()
        self.save_shelf(final=True)

        self.settings.set_window_geometry(self.saveGeometry())
        if self.tray is not None:
            self.tray.hide()  # otherwise a ghost icon can linger
        QApplication.quit()

    def open_settings(self) -> None:
        dialog = SettingsDialog(
            self,
            on_quit_mode=self.settings.on_quit_mode(),
            always_on_top=self.on_top_action.isChecked(),
            close_to_tray=self.close_to_tray_action.isChecked(),
            tray_available=self.tray is not None,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.settings.set_on_quit_mode(dialog.on_quit_mode())
            # Ticking these actions runs their existing handlers, which apply
            # the change and save it. Nothing is duplicated here.
            self.on_top_action.setChecked(dialog.always_on_top())
            if self.tray is not None:
                self.close_to_tray_action.setChecked(dialog.close_to_tray())
            self.notify("Settings saved")

    def schedule_save(self, *args) -> None:
        """Called after any change. The *args absorbs whatever the signal sends."""
        self.save_timer.start()

    def save_shelf(self, final: bool = False) -> None:
        """Write the shelf to disk. 'final' means we are quitting, so the
        'when QuickDrop quits' setting is applied to what gets written."""
        entries = self.model.entries()
        if final:
            mode = self.settings.on_quit_mode()
            if mode == "pinned":
                entries = [entry for entry in entries if entry[1]]  # entry[1] = pinned
            elif mode == "clear":
                entries = []
        storage.save_entries(self.shelf_file, entries)

    def toggle_visibility(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.show_and_raise()

    def show_and_raise(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()
        # A hidden window may lose "keep above", so apply it again.
        if self.on_top_action.isChecked():
            QTimer.singleShot(300, lambda: window_control.set_always_on_top(self, True))

    def handle_external_request(self, paths: list[str]) -> None:
        """Another QuickDrop launch (command line or file manager) sent us files."""
        if paths:
            self.add_paths_to_shelf(paths)
        self.show_and_raise()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self.tray is not None:
            self.tray.set_window_visible(True)

    def hideEvent(self, event: QHideEvent) -> None:
        super().hideEvent(event)
        if self.tray is not None:
            self.tray.set_window_visible(False)

    def show_context_menu(self, pos: QPoint) -> None:
        menu = QMenu(self)
        menu.addAction(self.open_action)
        menu.addAction(self.copy_path_action)
        menu.addAction(self.show_folder_action)
        menu.addSeparator()
        menu.addAction(self.pin_action)
        menu.addSeparator()
        menu.addAction(self.remove_action)
        menu.addAction(self.remove_missing_action)
        menu.addAction(self.clear_action)

        menu.addAction(self.settings_action)

        menu.addSeparator()
        menu.addAction(self.undo_action)
        menu.addAction(self.redo_action)
        menu.exec(self.view.viewport().mapToGlobal(pos))

    # --- Helpers ------------------------------------------------------

    def notify(self, text: str) -> None:
        """Show a message in the status bar for 4 seconds."""
        self.statusBar().showMessage(text, 4000)

    def selected_rows(self) -> list[int]:
        """Rows of the selected items in the *model*. The view may show a filtered
        list, so its row numbers differ; mapToSource translates them."""
        rows = {self.proxy.mapToSource(index).row() for index in self.view.selectedIndexes()}
        return sorted(rows)

    def selected_paths(self) -> list[Path]:
        paths = (self.model.path_at(row) for row in self.selected_rows())
        return [p for p in paths if p is not None]

    # --- What the actions do ------------------------------------------

    def open_selected(self) -> None:
        paths = self.selected_paths()
        if not paths:
            return

        if len(paths) > 10:
            answer = QMessageBox.question(
                self,
                "Open many items?",
                f"This will open {len(paths)} items at once. Continue?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        opened = missing = failed = 0
        for path in paths:
            if not path.exists():
                missing += 1
            elif actions.open_path(path):
                opened += 1
            else:
                failed += 1

        parts = []
        if opened:
            parts.append(f"Opened {opened}")
        if missing:
            parts.append(f"{missing} missing")
        if failed:
            parts.append(f"{failed} could not be opened")
        self.notify(", ".join(parts))

    def copy_selected_paths(self) -> None:
        paths = self.selected_paths()
        if paths:
            actions.copy_paths_to_clipboard(paths)
            self.notify(f"Copied {len(paths)} path(s) to the clipboard")

    def show_selected_in_folder(self) -> None:
        paths = self.selected_paths()
        if not paths:
            return
        if not actions.show_in_folder(paths[0]):
            self.notify("Could not open the file manager")
        elif len(paths) > 1:
            self.notify("Showing the first selected item")

    def toggle_pin_selected(self) -> None:
        rows = self.selected_rows()
        if not rows:
            return
        # If everything selected is already pinned, unpin; otherwise pin all.
        pin = not all(self.model.is_pinned(r) for r in rows)
        self.model.set_pinned(rows, pin)
        verb = "Pinned" if pin else "Unpinned"
        self.notify(f"{verb} {len(rows)} item(s)")

    def remove_with_undo(self, rows: list[int], text: str) -> None:
        """Remove rows through the undo stack, so the user can bring them back."""
        self.undo_stack.push(RemoveItemsCommand(self.model, rows, text))

    def remove_selected(self) -> None:
        rows = self.selected_rows()
        if rows:
            self.remove_with_undo(rows, f"Remove {len(rows)} item(s)")
            self.notify(f"Removed {len(rows)} item(s) · Ctrl+Z to undo")

    def remove_missing_items(self) -> None:
        rows = self.model.removable_missing_rows()
        if rows:
            self.remove_with_undo(rows, f"Remove {len(rows)} missing item(s)")
            message = f"Removed {len(rows)} missing item(s)"
            kept = self.model.missing_count()
            if kept:
                message += f", kept {kept} pinned missing item(s)"
            self.notify(message + " · Ctrl+Z to undo")

    def clear_shelf(self) -> None:
        rows = self.model.unpinned_rows()
        if rows:
            self.remove_with_undo(rows, f"Clear {len(rows)} item(s)")
            message = f"Cleared {len(rows)} item(s)"
            kept = self.model.pinned_count()
            if kept:
                message += f", kept {kept} pinned"
            self.notify(message + " · Ctrl+Z to undo")

    # --- Adding files -------------------------------------------------

    def add_paths_to_shelf(self, paths: list[str]) -> None:
        """The single place where files enter the shelf (button, drop, paste)."""
        added = self.model.add_paths(paths)
        if added and self.search_box.text():
            self.search_box.clear()  # otherwise the new items could stay hidden
        skipped = len(paths) - added

        message = f"Added {added} item(s)"
        if skipped:
            message += f", skipped {skipped} duplicate(s)"
        self.notify(message)

    def add_files_dialog(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Add files to the shelf")
        if files:
            self.add_paths_to_shelf(files)

    def paste_from_clipboard(self) -> None:
        mime = QGuiApplication.clipboard().mimeData()
        if mime is None:
            return
        paths = paths_from_mime(mime)
        if paths:
            self.add_paths_to_shelf(paths)
        else:
            self.notify("Clipboard has no files to paste")

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            "About QuickDrop",
            f"<h3>QuickDrop {__version__}</h3>"
            "<p>A floating shelf for files: drop them in, then drag them out, "
            "open them, or copy their paths.</p>"
            "<p>The shelf only holds references. QuickDrop never copies, "
            "moves, or changes your files.</p>"
            "<p>Free software, licensed under the GNU General Public License, "
            "version 3 or later.</p>",
        )
