"""Upload 图标业务子包（PRD 6.2、8.2）。

- upload：上传处理与删除（PRD 8.2.1、8.2.3）；
- check：Upload 目录对账（PRD 8.2.4）；
- common：只读查询与共享辅助；
- remote：链接上传与名称建议（PRD 8.2.1.1）。

写操作统一经 transactions.transaction 入口（PRD 6.4 每 Icon ≥1 Location
下限）；文件先行落盘（Icon ID 只在实际文件存在后生成），数据库记录事实。
"""

from .check import apply_upload_dir_check, find_upload_duplicates, scan_upload_dir
from .common import get_icon, get_location, resolve_icon_source_file
from .remote import import_remote_icon, suggested_icon_filename
from .upload import delete_upload_icon, process_upload, stage_upload_file

__all__ = [
    "apply_upload_dir_check",
    "delete_upload_icon",
    "find_upload_duplicates",
    "get_icon",
    "get_location",
    "import_remote_icon",
    "process_upload",
    "resolve_icon_source_file",
    "scan_upload_dir",
    "stage_upload_file",
    "suggested_icon_filename",
]
