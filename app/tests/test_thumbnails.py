"""A-003 Characterization Test：thumbnails.py 纯缩略图行为。"""

import queue

from PIL import Image

from icon_library import db, notifications, schema, thumbnails


def test_thumbnail_path(app_paths):
    assert thumbnails.thumbnail_path(app_paths, "I_1234abcd") == (
        app_paths.thumbnails_dir / "I_1234abcd.webp"
    )


def test_constants():
    assert thumbnails.THUMBNAIL_MAX_EDGE == 256
    assert thumbnails.SVG_RENDER_CAP == 1024
    assert thumbnails.PLACEHOLDER_SVG.startswith(b"<svg")


def test_generate_thumbnail_png(app_paths, tmp_path):
    src = tmp_path / "src.png"
    Image.new("RGBA", (300, 200), (255, 0, 0, 128)).save(src, "PNG")
    target = app_paths.thumbnails_dir / "I_abc.webp"
    assert thumbnails.generate_thumbnail(app_paths, "I_abc", src, target=target) is True
    assert target.is_file()
    with Image.open(target) as image:
        assert image.format == "WEBP"
        assert image.size[0] <= 256
        assert image.size[1] <= 256
        assert image.mode == "RGBA"


def test_generate_thumbnail_missing_source(app_paths, tmp_path):
    missing = tmp_path / "missing.png"
    assert thumbnails.generate_thumbnail(app_paths, "I_x", missing) is False


def test_remove_thumbnail(app_paths):
    target = app_paths.thumbnails_dir / "I_rm.webp"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"webp")
    thumbnails.remove_thumbnail(app_paths, "I_rm")
    assert not target.exists()


def test_svg_dimensions_width_height(tmp_path):
    svg = tmp_path / "a.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50"></svg>')
    assert thumbnails._svg_dimensions(svg) == (100.0, 50.0)


def test_svg_dimensions_viewbox(tmp_path):
    svg = tmp_path / "b.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 480"></svg>')
    assert thumbnails._svg_dimensions(svg) == (640.0, 480.0)


def test_svg_dimensions_unknown(tmp_path):
    bad = tmp_path / "c.svg"
    bad.write_text("not svg")
    assert thumbnails._svg_dimensions(bad) is None


def test_generate_animated_gif_uses_first_frame(app_paths, tmp_path):
    """F-001：GIF 缩略图取首帧静态尺寸，而非后续帧。"""
    src = tmp_path / "animated.gif"
    first = Image.new("RGBA", (64, 48), (255, 0, 0, 255))
    second = Image.new("RGBA", (8, 8), (0, 255, 0, 255))
    first.save(
        src, save_all=True, append_images=[second], duration=100, loop=0, format="GIF"
    )
    assert thumbnails.generate_thumbnail(app_paths, "I_gif00001", src) is True
    with Image.open(thumbnails.thumbnail_path(app_paths, "I_gif00001")) as image:
        assert image.size == (64, 48)


def test_generate_thumbnail_captures_error_into_sink(app_paths, tmp_path):
    """generate_thumbnail 失败时把异常写入 error_sink。"""
    src = tmp_path / "broken.png"
    src.write_bytes(b"not-an-image")
    sink = []
    assert thumbnails.generate_thumbnail(app_paths, "I_bad", src, error_sink=sink) is False
    assert sink  # 捕获到生成异常文本


def _make_worker(app_paths):
    worker = thumbnails.ThumbnailWorker.__new__(thumbnails.ThumbnailWorker)
    worker.paths = app_paths
    worker._jobs = queue.Queue()
    return worker


def test_worker_retries_once_then_records_failure(app_paths, monkeypatch):
    """F-002：首次失败 + 1 次重试仍失败 → 记录 thumbnail_failed，不再无限重试。"""
    monkeypatch.setattr(thumbnails.time, "sleep", lambda _: None)
    monkeypatch.setattr(thumbnails, "generate_thumbnail", lambda *a, **k: False)
    recorded = []
    monkeypatch.setattr(
        thumbnails, "_record_thumbnail_failure",
        lambda paths, icon_id, error: recorded.append((icon_id, error)),
    )
    worker = _make_worker(app_paths)
    worker._process("I_aaaa", "missing.png", 1)
    assert worker._jobs.get_nowait() == ("I_aaaa", "missing.png", 2)
    worker._process("I_aaaa", "missing.png", 2)
    assert recorded == [("I_aaaa", None)]
    assert thumbnails.MAX_ATTEMPTS == 2


def test_worker_retry_success_clears_pending(app_paths, monkeypatch):
    """F-002/F-003：第二次重试成功 → 清除 pending，不记录失败。"""
    counter = {"n": 0}

    def fake_generate(*args, **kwargs):
        counter["n"] += 1
        return counter["n"] > 1  # 首次失败，重试成功

    monkeypatch.setattr(thumbnails.time, "sleep", lambda _: None)
    monkeypatch.setattr(thumbnails, "generate_thumbnail", fake_generate)
    cleared = []
    recorded = []
    monkeypatch.setattr(
        thumbnails, "_clear_pending", lambda paths, icon_id: cleared.append(icon_id)
    )
    monkeypatch.setattr(
        thumbnails, "_record_thumbnail_failure",
        lambda paths, icon_id, error: recorded.append(icon_id),
    )
    worker = _make_worker(app_paths)
    worker._process("I_aaaa", "ok.png", 1)
    worker._process("I_aaaa", "ok.png", 2)
    assert cleared == ["I_aaaa"]
    assert recorded == []


def test_worker_success_clears_pending(app_paths, monkeypatch):
    """F-003：成功生成即清除遗留 thumbnail_failed pending。"""
    monkeypatch.setattr(thumbnails, "generate_thumbnail", lambda *a, **k: True)
    cleared = []
    monkeypatch.setattr(
        thumbnails, "_clear_pending", lambda paths, icon_id: cleared.append(icon_id)
    )
    worker = _make_worker(app_paths)
    worker._process("I_aaaa", "ok.png", 1)
    assert cleared == ["I_aaaa"]


def test_record_thumbnail_failure_writes_pending_and_notification(app_paths):
    """F-002：尽力重试仍失败 → pending_issue 与 notification 同时落库。"""
    schema.initialize(app_paths)
    thumbnails._record_thumbnail_failure(app_paths, "I_dddd", "boom")
    notifications.flush(app_paths)
    conn = db.connect(app_paths)
    try:
        pend = conn.execute(
            "SELECT * FROM pending_issue WHERE kind='thumbnail_failed'"
            " AND issue_key='I_dddd'"
        ).fetchone()
        assert pend is not None
        assert pend["attempt_count"] == 1
        assert pend["last_error"] == "boom"
        note = conn.execute(
            "SELECT * FROM notification WHERE category='thumbnail'"
        ).fetchone()
        assert note is not None
        assert note["event_type"] == "generate_failed"
        assert note["result_code"] == "error"
    finally:
        conn.close()


def test_clear_pending_removes_existing(app_paths):
    """F-003：成功后清除已存在的 thumbnail_failed pending。"""
    schema.initialize(app_paths)
    thumbnails._record_thumbnail_failure(app_paths, "I_eeee", "boom")
    thumbnails._clear_pending(app_paths, "I_eeee")
    conn = db.connect(app_paths)
    try:
        assert conn.execute(
            "SELECT count(*) FROM pending_issue WHERE kind='thumbnail_failed'"
            " AND issue_key='I_eeee'"
        ).fetchone()[0] == 0
    finally:
        conn.close()
