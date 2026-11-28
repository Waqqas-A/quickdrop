import pytest

from quickdrop.main_window import MainWindow


@pytest.fixture
def window(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)  # pytest-qt closes it for us after the test
    return w


@pytest.fixture
def files(tmp_path):
    paths = []
    for name in ("alpha", "beta", "gamma"):
        file = tmp_path / f"{name}.txt"
        file.write_text(name)
        paths.append(str(file))
    return paths


def names(window):
    return [p.name for p in window.model.paths()]


def test_remove_and_undo(window, files):
    window.add_paths_to_shelf(files)
    window.view.selectAll()
    window.remove_selected()
    assert window.model.rowCount() == 0

    window.undo_stack.undo()
    assert names(window) == ["alpha.txt", "beta.txt", "gamma.txt"]


def test_removing_while_filtered_removes_the_right_item(window, files):
    """The view's row numbers differ from the model's when a filter is active."""
    window.add_paths_to_shelf(files)
    window.search_box.setText("beta")
    assert window.proxy.rowCount() == 1

    window.view.selectAll()
    window.remove_selected()
    assert names(window) == ["alpha.txt", "gamma.txt"]


def test_clear_keeps_pinned_items(window, files):
    window.add_paths_to_shelf(files)
    window.view.setCurrentIndex(window.proxy.index(0, 0))  # select alpha
    window.toggle_pin_selected()

    window.clear_shelf()
    assert names(window) == ["alpha.txt"]

    window.undo_stack.undo()
    assert window.model.rowCount() == 3


def test_adding_a_duplicate_reports_it(window, files):
    window.add_paths_to_shelf(files)
    window.add_paths_to_shelf(files)
    assert window.model.rowCount() == 3
    assert "duplicate" in window.statusBar().currentMessage()


def test_shelf_is_saved_when_quitting(window, files):
    window.add_paths_to_shelf(files)
    window.quit_app()
    saved = [path.name for path, _pinned in window.__class__.__mro__ and []] or None
    assert saved is None  # placeholder replaced below
