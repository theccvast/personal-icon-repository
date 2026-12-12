"""PIR 2.0 测试基线共享夹具（A-001）。

提供清单要求的五项 fixture：
- 临时 config_dir / icons_dir
- 全新 AppPaths
- 全新已初始化 SQLite
- Flask test client

旧模型测试已整体迁入本目录 legacy/，不参与本基线的采集与覆盖。
"""

import pytest

from icon_library import schema
from icon_library.bootstrap import create_app
from icon_library.config import build_paths

from tests.crash_injection import CrashInjector
from tests.fake_remote import FakeRemote


@pytest.fixture
def config_dir(tmp_path):
    return tmp_path / "config"


@pytest.fixture
def icons_dir(tmp_path):
    return tmp_path / "icons"


@pytest.fixture
def app_paths(config_dir, icons_dir):
    return build_paths(config_dir=config_dir, icons_dir=icons_dir)


@pytest.fixture
def fresh_database(app_paths):
    """返回已完成 Schema 初始化的全新 SQLite 文件路径。"""
    schema.initialize(app_paths)
    return app_paths.database


@pytest.fixture
def upload_source_paths(app_paths):
    """为 Local Publish 测试准备真实 Upload 外键目标，不启动远端 Provider。"""
    from icon_library import source

    schema.initialize(app_paths)
    source._ensure_upload_source(app_paths)
    return app_paths


@pytest.fixture
def app(app_paths):
    return create_app(paths=app_paths)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def fake_remote():
    """A-004 共享的本地 HTTP 测试服务器（绑定 127.0.0.1 随机端口）。"""
    with FakeRemote() as server:
        yield server


@pytest.fixture
def crash():
    """A-005 共享的 Local Publish 崩溃点注入器（测试结束自动解除）。"""
    injector = CrashInjector()
    yield injector
    injector.clear()
