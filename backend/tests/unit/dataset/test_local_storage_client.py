"""
Unit tests for src.infrastructure.storage.local_client.
"""

import pytest

from src.infrastructure.storage.local_client import LocalObjectStorageClient


def test_write_and_object_exists(tmp_path):
    client = LocalObjectStorageClient(str(tmp_path))

    assert client.object_exists("foo/bar.png") is False
    client.write_bytes("foo/bar.png", b"hello world")
    assert client.object_exists("foo/bar.png") is True


def test_generate_upload_and_download_urls_are_file_uris(tmp_path):
    client = LocalObjectStorageClient(str(tmp_path))

    upload_url = client.generate_upload_url("a/b.png", "image/png")
    download_url = client.generate_download_url("a/b.png")

    assert upload_url.startswith("file://")
    assert download_url.startswith("file://")


def test_delete_object_removes_the_file(tmp_path):
    client = LocalObjectStorageClient(str(tmp_path))
    client.write_bytes("x.png", b"data")

    client.delete_object("x.png")

    assert client.object_exists("x.png") is False


def test_delete_nonexistent_object_does_not_raise(tmp_path):
    client = LocalObjectStorageClient(str(tmp_path))

    client.delete_object("never-existed.png")  # should not raise


def test_path_traversal_is_rejected(tmp_path):
    client = LocalObjectStorageClient(str(tmp_path))

    with pytest.raises(ValueError):
        client.object_exists("../../etc/passwd")


def test_copy_from_local_path(tmp_path):
    source = tmp_path / "source.txt"
    source.write_text("original content")
    client = LocalObjectStorageClient(str(tmp_path / "storage"))

    client.copy_from_local_path("copied.txt", str(source))

    assert client.object_exists("copied.txt") is True
