import os
import tempfile
from pathlib import Path

from icon_library.catalog.metadata import IMAGE_EXTENSIONS


def save_custom_icon(source, filename, upload_dir, overwrite=False):
    filename = Path(filename or '').name
    if not filename or not filename.lower().endswith(IMAGE_EXTENSIONS):
        raise ValueError('文件格式不支持')

    upload_dir.mkdir(parents=True, exist_ok=True)
    destination = upload_dir / filename
    if destination.exists() and not overwrite:
        raise FileExistsError(filename)

    fd, temporary_path = tempfile.mkstemp(prefix='.icon-', suffix='.tmp', dir=upload_dir)
    try:
        with os.fdopen(fd, 'wb') as target:
            while True:
                chunk = source.read(64 * 1024)
                if not chunk:
                    break
                target.write(chunk)
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary_path, destination)
    finally:
        if os.path.exists(temporary_path):
            os.unlink(temporary_path)
    return destination
