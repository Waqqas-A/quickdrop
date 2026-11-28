import pytest
from PySide6.QtCore import Qt

from quickdrop.shelf_model import ShelfModel


@pytest.fixture
def model():
    return ShelfModel()


@pytest.fixture
def files(tmp_path):
    """Four real files: a.txt, b.txt, c.txt, d.txt."""
    paths = []
    for name in "abcd":
        file = tmp_path / f"{name}.txt"
        file.write_text(name)
        paths.append(file)
    return paths


def test_adding_files(model, files):
    assert model.add_paths([str(p) for p in files]) == 4
    assert model.rowCount() == 4


def test_duplicates_are_skipped(model, files):
    model.add_paths([str(files[0])])
    assert model.add_paths([str(files[0]), str(files[1])]) == 1  # only b is new
    assert model.rowCount() == 2


def test_duplicates_within_one_batch_are_skipped(model, files):
    assert model.add_paths([str(files[0]), str(files[0])]) == 1


def test_take_and_restore_keep_position_and_pin(model, files):
    model.add_paths([str(p) for p in files])
    model.set_pinned([2], True)  # pin c.txt

    taken = model.take_rows([1, 2])  # remove b and c
    assert [p.name for p in model.paths()] == ["a.txt", "d.txt"]

    model.restore(taken)
    assert [p.name for p in model.paths()] == ["a.txt", "b.txt", "c.txt", "d.txt"]
    assert model.is_pinned(2) is True


def test_restore_does_not_create_duplicates(model, files):
    model.add_paths([str(files[0])])
    taken = model.take_rows([0])
    model.add_paths([str(files[0])])  # the user added it again meanwhile
    assert model.restore(taken) == 0
    assert model.rowCount() == 1


def test_unpinned_rows_leaves_pinned_items_out(model, files):
    model.add_paths([str(p) for p in files])
    model.set_pinned([0, 3], True)
    assert model.unpinned_rows() == [1, 2]


def test_pinning_and_unpinning(model, files):
    model.add_paths([str(files[0])])
    assert model.set_pinned([0], True) == 1
    assert model.set_pinned([0], True) == 0  # already pinned, nothing changed
    assert model.set_pinned([0], False) == 1


def test_missing_files_are_detected_and_restored(model, files):
    model.add_paths([str(p) for p in files])
    files[1].unlink()

    assert model.refresh_missing() is True
    assert model.missing_count() == 1
    assert model.refresh_missing() is False  # nothing changed since

    files[1].write_text("back")
    assert model.refresh_missing() is True
    assert model.missing_count() == 0


def test_files_missing_on_load_are_marked(model, files):
    files[0].unlink()
    model.set_entries([(files[0], False), (files[1], True)])
    assert model.missing_count() == 1
    assert model.is_pinned(1) is True


def test_removable_missing_rows_skip_pinned(model, files):
    model.add_paths([str(p) for p in files])
    model.set_pinned([0], True)
    files[0].unlink()
    files[1].unlink()
    model.refresh_missing()
    assert model.removable_missing_rows() == [1]  # row 0 is missing but pinned


def test_missing_files_cannot_be_dragged(model, files):
    model.add_paths([str(files[0])])
    index = model.index(0)
    assert bool(model.flags(index) & Qt.ItemFlag.ItemIsDragEnabled)

    files[0].unlink()
    model.refresh_missing()
    assert not bool(model.flags(index) & Qt.ItemFlag.ItemIsDragEnabled)
    assert model.mimeData([index]).urls() == []


def test_entries_round_trip(model, files):
    model.add_paths([str(files[0]), str(files[1])])
    model.set_pinned([1], True)

    other = ShelfModel()
    other.set_entries(model.entries())
    assert other.entries() == model.entries()


def test_total_size_counts_only_existing_files(model, files):
    model.add_paths([str(p) for p in files])  # each file holds one character
    assert model.total_size() == 4
    files[0].unlink()
    model.refresh_missing()
    assert model.total_size() == 3
