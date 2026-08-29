"""I-001~I-005：Notification DTO / Single Writer / 失败不回滚 / Retention / Read API。"""

import threading

from icon_library import db, notifications, schema, settings


def _icon_count(app_paths):
    conn = db.connect(app_paths)
    try:
        return conn.execute("SELECT count(*) FROM notification").fetchone()[0]
    finally:
        conn.close()


def _icon_row(app_paths, icon_id):
    conn = db.connect(app_paths)
    try:
        return conn.execute(
            "SELECT * FROM icon WHERE icon_id = ?", (icon_id,)
        ).fetchone()
    finally:
        conn.close()


def test_enqueue_writes_created_at_ms(app_paths):
    schema.initialize(app_paths)
    notifications.enqueue(
        app_paths,
        category="core",
        event_type="publish_recovery_failed",
        result_code="error",
        context={"a": 1},
    )
    notifications.flush(app_paths)
    conn = db.connect(app_paths)
    try:
        row = conn.execute("SELECT * FROM notification").fetchone()
    finally:
        conn.close()
    assert row is not None
    assert row["category"] == "core"
    assert row["event_type"] == "publish_recovery_failed"
    assert row["is_read"] == 0
    assert row["created_at"] > 1_000_000_000_000  # UTC Unix ms



def _make_writer(app_paths):
    """构造不启动线程的 Writer，用于确定性验证队列行为。"""
    writer = notifications.NotificationWriter.__new__(notifications.NotificationWriter)
    writer.paths = app_paths
    writer._queue = notifications.deque(maxlen=notifications.QUEUE_MAX_SIZE)
    writer._in_flight = False
    writer._cond = threading.Condition()
    return writer


def test_queue_is_bounded_ring_drops_oldest(app_paths):
    """I-002：有限 Queue / 环形顺序——满时丢弃最旧，保留最新。"""
    writer = _make_writer(app_paths)
    for i in range(notifications.QUEUE_MAX_SIZE + 5):
        writer.enqueue(
            notifications.NotificationEvent(
                category="core", event_type="publish_recovery_failed",
                result_code="error", context={"i": i},
            )
        )
    with writer._cond:
        items = list(writer._queue)
    assert len(items) == notifications.QUEUE_MAX_SIZE
    assert items[0].context == {"i": 5}  # 最旧 0..4 被丢弃
    assert items[-1].context == {"i": notifications.QUEUE_MAX_SIZE + 4}


def test_writer_queue_capped_at_maxlen(app_paths):
    schema.initialize(app_paths)
    writer = notifications.start_notification_writer(app_paths)
    assert writer._queue.maxlen == notifications.QUEUE_MAX_SIZE

def test_enqueue_trims_to_retention_limit(app_paths):
    schema.initialize(app_paths)
    settings.update_settings(app_paths, {"notification_retention_limit": 10})
    for _ in range(12):
        notifications.enqueue(
            app_paths,
            category="core",
            event_type="publish_recovery_failed",
            result_code="error",
        )
    notifications.flush(app_paths)
    assert _icon_count(app_paths) == 10
    conn = db.connect(app_paths)
    try:
        ids = [row["id"] for row in conn.execute("SELECT id FROM notification ORDER BY id")]
    finally:
        conn.close()
    # 裁剪保留最新 10 条：最旧 2 条应被删除
    assert len(ids) == 10
    assert min(ids) > 2


def test_notification_failure_does_not_rollback_business(app_paths, monkeypatch):
    schema.initialize(app_paths)
    icon_id = "I_aaaaaaaa"
    conn = db.connect(app_paths)
    try:
        conn.execute(
            "INSERT INTO icon (icon_id, filename, content_hash, source_url, status, file_status)"
            " VALUES (?, 'a.png', ?, NULL, 'active', 'available')",
            (icon_id, "a" * 64),
        )
        conn.commit()
    finally:
        conn.close()

    def _fail(_self, _event):
        raise RuntimeError("forced notification failure")

    monkeypatch.setattr(notifications.NotificationWriter, "_write", _fail)

    from icon_library import integrity

    integrity.scan(app_paths)
    notifications.flush(app_paths)

    # 业务事实（file_status=missing + pending）已提交，通知写库失败只 log，不回滚
    row = _icon_row(app_paths, icon_id)
    assert row["file_status"] == "missing"
    conn = db.connect(app_paths)
    try:
        pend = conn.execute(
            "SELECT * FROM pending_issue WHERE kind='icon_missing' AND issue_key=?",
            (icon_id,),
        ).fetchone()
    finally:
        conn.close()
    assert pend is not None


def test_enqueue_ignores_invalid_cross_field_combination(app_paths):
    schema.initialize(app_paths)
    notifications.enqueue(app_paths, category="sync", event_type="ok", context={})
    notifications.flush(app_paths)
    assert _icon_count(app_paths) == 0


def test_notification_read_api(app_paths, client):
    # create_app 已初始化 schema 并启动 writer
    notifications.enqueue(
        app_paths,
        category="integrity",
        event_type="icon_missing",
        result_code="error",
        context={"i": 1},
    )
    notifications.enqueue(
        app_paths,
        category="thumbnail",
        event_type="generate_failed",
        result_code="error",
    )
    notifications.flush(app_paths)

    resp = client.get("/api/notifications")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["total"] == 2
    assert body["items"][0]["event_type"] == "generate_failed"  # 倒序
    assert all(item["is_read"] == 0 for item in body["items"])

    first_id = body["items"][0]["id"]
    assert client.post(f"/api/notifications/{first_id}/read").status_code == 204
    unread = client.get("/api/notifications?unread=true").get_json()
    assert unread["total"] == 1

    assert client.post("/api/notifications/read-all").status_code == 204
    assert client.get("/api/notifications?unread=true").get_json()["total"] == 0
