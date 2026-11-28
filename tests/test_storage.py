import json
from pathlib import Path

from quickdrop import storage


def test_save_and_load_round_trip(tmp_path):
    file = tmp_path / "shelf.json"
    entries = [(Path("/a/one.txt"), False), (Path("/b/two.txt"), True)]

    assert storage.save_entries(file, entries) is True
    assert storage.load_entries(file) == entries


def test_missing_file_gives_empty_shelf(tmp_path):
    assert storage.load_entries(tmp_path / "nothing.json") == []


def test_damaged_file_gives_empty_shelf(tmp_path):
    file = tmp_path / "shelf.json"
    file.write_text("this is not json")
    assert storage.load_entries(file) == []


def test_odd_contents_are_skipped(tmp_path):
    file = tmp_path / "shelf.json"
    data = {"items": [{"path": "/ok.txt"}, {"path": 5}, "junk", {"nopath": True}]}
    file.write_text(json.dumps(data))
    assert storage.load_entries(file) == [(Path("/ok.txt"), False)]


def test_save_creates_folders_and_leaves_no_temp_file(tmp_path):
    file = tmp_path / "deep" / "folder" / "shelf.json"
    assert storage.save_entries(file, []) is True
    assert file.exists()
    assert not file.with_suffix(".tmp").exists()
