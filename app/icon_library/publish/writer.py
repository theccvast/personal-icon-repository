"""单一 Icon Asset 写入边界（E-010）。

同属 Icon Asset 持久化写业务的 create / overwrite / rename /
permanent_delete / repair 共用同一进程内锁，保证受控串行；不同业务
（如 Notification Writer）不共享此锁。
"""

import threading
from functools import wraps

_ICON_ASSET_LOCK = threading.Lock()


def icon_asset_writer(func):
    """使高风险 Icon Asset 写操作共享同一写入边界。"""

    @wraps(func)
    def wrapper(*args, **kwargs):
        with _ICON_ASSET_LOCK:
            return func(*args, **kwargs)

    return wrapper
