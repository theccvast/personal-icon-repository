"""C-009：Hash 统一由 Validator / Stream 结果产生，收敛为单一 content_hash。"""

import io
import sqlite3

from icon_library import content
from icon_library.validation import validate_content


def test_sha256_stream_matches_sha256_file(tmp_path):
    path = tmp_path / "a.png"
    path.write_bytes(bytes(range(256)) * 16)
    with open(path, "rb") as source:
        assert content.sha256_stream(source) == content.sha256_file(path)
    assert len(content.sha256_file(path)) == 64


def test_hashing_writer_matches_sha256_file(tmp_path):
    payload = bytes(range(256)) * 16
    path = tmp_path / "a.png"
    path.write_bytes(payload)
    target = io.BytesIO()
    writer = content.HashingWriter(target)
    for offset in range(0, len(payload), 64):
        writer.write(payload[offset : offset + 64])
    assert writer.hexdigest() == content.sha256_file(path)
    assert target.getvalue() == payload


def test_all_hash_producers_converge(tmp_path):
    body = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>'
    path = tmp_path / "a.svg"
    path.write_text(body, encoding="utf-8")

    validator_hash = validate_content(path, "a.svg").content_hash
    file_hash = content.sha256_file(path)

    target = io.BytesIO()
    writer = content.HashingWriter(target)
    encoded = body.encode("utf-8")
    for offset in range(0, len(encoded), 7):
        writer.write(encoded[offset : offset + 7])

    assert validator_hash == file_hash == writer.hexdigest()
    assert len(validator_hash) == 64


def test_icon_schema_has_single_content_hash_column(fresh_database):
    conn = sqlite3.connect(fresh_database)
    try:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(icon)")}
    finally:
        conn.close()
    assert "content_hash" in columns
    assert not (columns & {"upload_hash", "sync_hash", "remote_hash"})
