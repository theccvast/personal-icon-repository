#!/usr/bin/env python3
"""备份测试实例（WAL 安全）：先 checkpoint 再整体复制 config + icons（服务需已停止）。

用法：python backup_instance.py <config_dir> <icons_dir> <backup_dir>
"""
import sqlite3
import shutil
import sys
from pathlib import Path


def main() -> None:
    config_dir, icons_dir, backup_dir = (Path(arg) for arg in sys.argv[1:4])
    if backup_dir.exists():
        sys.exit(f"备份目录已存在，拒绝覆盖: {backup_dir}")
    database = config_dir / "icon-library.sqlite3"
    if not database.is_file():
        sys.exit(f"数据库不存在: {database}")
    conn = sqlite3.connect(database)
    try:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        conn.close()
    backup_dir.mkdir(parents=True)
    shutil.copytree(config_dir, backup_dir / config_dir.name)
    shutil.copytree(icons_dir, backup_dir / icons_dir.name)
    print(f"已备份 → {backup_dir} (config + icons)")


if __name__ == "__main__":
    main()
