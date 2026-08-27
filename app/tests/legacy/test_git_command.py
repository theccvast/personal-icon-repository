"""Git 命令无响应判定与取消测试（PRD 8.5.2 第 7 条）。"""

import threading

from icon_library import schema
from icon_library.config import build_paths
from icon_library.settings import update_settings
from icon_library.sync.git import git_environment
from icon_library.sync.git import SyncCancelled, run_git_command


def test_idle_timeout_terminates_silent_command():
    """连续无输出超过 idle_timeout → 判定无响应并终止（非固定总时长）。"""
    result = run_git_command(
        ["sh", "-c", "echo start; sleep 10"],
        idle_timeout_seconds=1,
    )
    assert result.returncode == 124
    assert "idle timeout" in result.stderr
    assert "start" in result.stdout


def test_ongoing_output_not_killed_by_idle_rule():
    """持续输出不会被固定秒数强行终止。"""
    result = run_git_command(
        ["sh", "-c", "i=0; while [ $i -lt 5 ]; do echo tick-$i; i=$((i+1)); sleep 0.2; done"],
        idle_timeout_seconds=1,
    )
    assert result.returncode == 0
    assert "tick-4" in result.stdout


def test_cancel_raises_sync_cancelled():
    event = threading.Event()
    event.set()
    try:
        run_git_command(["sh", "-c", "sleep 10"], cancel_event=event)
    except SyncCancelled:
        return
    raise AssertionError("取消事件应抛 SyncCancelled")


def test_git_environment_settings_proxy_takes_precedence(tmp_path, monkeypatch):
    """settings.sync_proxy_url 优先于环境变量（决策记录第 7 节）。"""
    paths = build_paths(
        config_dir=tmp_path / "config", icons_dir=tmp_path / "icons"
    )
    schema.initialize(paths)
    update_settings(paths, {"sync_proxy_url": "socks5://127.0.0.1:7890"})
    monkeypatch.setenv("ICON_REPOSITORY_CONFIG_DIR", str(paths.config_dir))
    monkeypatch.setenv("ALL_PROXY", "http://env.example.com:8080")
    env = git_environment()
    assert env["ALL_PROXY"] == "socks5://127.0.0.1:7890"
    assert env["all_proxy"] == "socks5://127.0.0.1:7890"


def test_git_environment_falls_back_to_env_proxy(tmp_path, monkeypatch):
    """未配置设置值时回退环境变量（现状行为保持）。"""
    paths = build_paths(
        config_dir=tmp_path / "config", icons_dir=tmp_path / "icons"
    )
    schema.initialize(paths)
    monkeypatch.setenv("ICON_REPOSITORY_CONFIG_DIR", str(paths.config_dir))
    monkeypatch.setenv("ALL_PROXY", "http://env.example.com:8080")
    env = git_environment()
    assert env["ALL_PROXY"] == "http://env.example.com:8080"


def test_git_environment_without_db_no_proxy(tmp_path, monkeypatch):
    """无数据库（未初始化）时既不注入代理也不创建空库文件（决策记录第 7 节）。"""
    config_dir = tmp_path / "config"
    monkeypatch.setenv("ICON_REPOSITORY_CONFIG_DIR", str(config_dir))
    monkeypatch.delenv("ALL_PROXY", raising=False)
    monkeypatch.delenv("all_proxy", raising=False)
    env = git_environment()
    assert "ALL_PROXY" not in env
    assert "all_proxy" not in env
    assert not (config_dir / "icon-library.sqlite3").exists()
