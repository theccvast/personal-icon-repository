"""启动恢复扫描（E-009）。"""

import hashlib
import json
import logging
import time

from .. import db
from ..config import AppPaths
from ..transactions import transaction
from .journal import delete_journal
from .manifest import MANIFEST_NAME, cleanup_job, load_manifest, recover_file_ops

logger = logging.getLogger(__name__)


def recover_pending_jobs(paths: AppPaths) -> int:
    """扫描 local_publish_journal，逐 Job 按 phase 处理，返回失败数量。

    preparing → 放弃准备数据；publishing → 按 manifest 恢复旧状态；
    committed → 保留新业务状态，只 cleanup；清单缺失或 SHA 不匹配时记录
    core failure 并保留 Journal，不做猜测修复。
    """
    conn = db.connect(paths)
    try:
        journals = conn.execute(
            "SELECT * FROM local_publish_journal ORDER BY id"
        ).fetchall()
    finally:
        conn.close()

    failures = 0
    for journal in journals:
        job_id = journal["id"]
        phase = journal["phase"]
        job_dir = paths.publish_dir / str(job_id)
        try:
            if phase == "preparing":
                cleanup_job(job_dir)
                delete_journal(paths, job_id)
            elif phase == "publishing":
                manifest = load_manifest(job_dir)
                if manifest is None:
                    raise RuntimeError("发布清单缺失，无法恢复")
                if _manifest_sha256(job_dir) != journal["manifest_sha256"]:
                    raise RuntimeError("发布清单 SHA 不匹配，无法恢复")
                recover_file_ops(paths, job_dir, manifest)
                cleanup_job(job_dir)
                delete_journal(paths, job_id)
            elif phase == "committed":
                cleanup_job(job_dir)
                delete_journal(paths, job_id)
        except Exception as error:
            failures += 1
            logger.exception("恢复未完成发布失败 job=%s", job_id)
            _record_core_error(paths, job_id, str(error))
    return failures


def _manifest_sha256(job_dir) -> str:
    manifest_path = job_dir / MANIFEST_NAME
    digest = hashlib.sha256()
    with open(manifest_path, "rb") as source:
        for chunk in iter(lambda: source.read(64 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _record_core_error(paths: AppPaths, job_id: int, detail: str) -> None:
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO notification"
            " (category, event_type, result_code, context, technical_detail,"
            "  is_read, created_at)"
            " VALUES ('core', 'publish_recovery_failed', 'error', ?, ?, 0, ?)",
            (json.dumps({"job_id": job_id}), detail, int(time.time())),
        )
