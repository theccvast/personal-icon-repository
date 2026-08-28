#!/usr/bin/env python3
"""恢复测试实例：把当前 config/icons 挪到 .polluted-<时间戳> 保留现场，再从备份复制。

用法：python restore_instance.py <backup_dir> <config_dir> <icons_dir>
"""
import shutil
import sys
import time
from pathlib import Path


def main() -> None:
    backup_dir, config_dir, icons_dir = (Path(arg) for arg in sys.argv[1:4])
    stamp = int(time.time())
    for target in (config_dir, icons_dir):
        if target.exists():
            target.rename(target.with_name(target.name + f".polluted-{stamp}"))
        restored = backup_dir / target.name
        if not restored.is_dir():
            sys.exit(f"备份中缺少目录: {restored}")
        shutil.copytree(restored, target)
    print(f"已从 {backup_dir} 恢复 config + icons")


if __name__ == "__main__":
    main()
