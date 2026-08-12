import tempfile
import unittest
from pathlib import Path
from unittest import mock

from icon_library.libraries.upstream import sync as sync_module


class UpstreamSyncTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.enabled = True
        self.library = {
            "id": "a13f",
            "name": "HD-Icons",
            "link": "https://github.com/xushier/HD-Icons.git",
            "directory": "hd-icons",
        }
        self.threads = []

        class FakeThread:
            def __init__(inner_self, target, daemon):
                inner_self.target = target
                inner_self.daemon = daemon
                self.threads.append(inner_self)

            def start(inner_self):
                return None

        self.generate_thumbnails = mock.Mock()
        self.save_manifest = mock.Mock()
        self.service = sync_module.UpstreamSync(
            libraries_dir=lambda: self.root / "libraries",
            thumbnails_dir=lambda: self.root / "thumbnails",
            upstream_source=self.library["link"],
            is_enabled=lambda: self.enabled,
            ensure_library=lambda: self.library,
            resolve_library_path=lambda library: self.root / "libraries" / library["directory"],
            upstream_library_path=lambda: self.root / "libraries" / self.library["directory"],
            count_icons=lambda directory: len(list(directory.rglob("*.svg"))) if directory.exists() else 0,
            thumbnail_path=lambda root, library_id: root / "libraries" / library_id,
            generate_thumbnails=self.generate_thumbnails,
            save_manifest=self.save_manifest,
            logger=mock.Mock(),
            thread_factory=FakeThread,
            sleep=lambda seconds: None,
        )

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_state_returns_copy(self):
        state = self.service.state()
        state["in_progress"] = True

        self.assertFalse(self.service.state()["in_progress"])

    def test_start_deduplicates_worker_and_updates_state(self):
        with mock.patch.object(
            self.service,
            "sync_now",
            return_value={"success": True, "message": "同步完成"},
        ) as sync_now:
            first = self.service.start()
            second = self.service.start()
            self.assertEqual(len(self.threads), 1)
            self.assertTrue(first["syncing"])
            self.assertEqual(second["message"], "HD-Icons 图标库正在同步")
            self.threads[0].target()

        sync_now.assert_called_once_with()
        self.assertEqual(
            self.service.state(),
            {
                "in_progress": False,
                "last_message": "同步完成",
                "last_success": True,
            },
        )

    def test_worker_clears_state_after_unexpected_exception(self):
        with mock.patch.object(
            self.service,
            "sync_now",
            side_effect=RuntimeError("unexpected failure"),
        ):
            self.service.start()
            self.threads[0].target()

        self.assertEqual(
            self.service.state(),
            {
                "in_progress": False,
                "last_message": "HD-Icons 图标库同步失败，请查看容器日志",
                "last_success": False,
            },
        )
        self.service._logger.exception.assert_called_once()

    def test_disabled_start_does_not_create_worker(self):
        self.enabled = False

        result = self.service.start()

        self.assertTrue(result["disabled"])
        self.assertEqual(self.threads, [])

    def test_auto_check_waits_before_first_sync(self):
        class StopLoop(Exception):
            pass

        self.service._sleep = mock.Mock(side_effect=StopLoop)
        with mock.patch.object(self.service, "start") as start:
            with self.assertRaises(StopLoop):
                self.service.auto_check_updates()

        start.assert_not_called()

    def test_clear_stale_directories_preserves_other_libraries(self):
        libraries_dir = self.root / "libraries"
        stale = libraries_dir / ".hd-icons-sync-stale"
        unrelated = libraries_dir / "another-library"
        stale.mkdir(parents=True)
        unrelated.mkdir()

        self.service.clear_stale_sync_directories()

        self.assertFalse(stale.exists())
        self.assertTrue(unrelated.exists())

    def test_clone_uses_temporary_directory_and_generates_target_thumbnails(self):
        commands = []

        def clone(command, *args, **kwargs):
            commands.append(command)
            target = Path(command[-1])
            (target / "svg").mkdir(parents=True)
            (target / "svg" / "example.svg").write_text("<svg></svg>", encoding="utf-8")
            return sync_module.subprocess.CompletedProcess(command, 0, "", "")

        with (
            mock.patch.object(sync_module, "is_git_repository", return_value=False),
            mock.patch.object(sync_module, "run_git_command", side_effect=clone),
        ):
            result = self.service.sync_now()

        upstream_directory = self.root / "libraries" / "hd-icons"
        self.assertTrue(result["success"])
        self.assertEqual(commands[0][:3], ["git", "clone", self.library["link"]])
        self.assertEqual(len(commands[0]), 4)
        self.assertTrue((upstream_directory / "svg" / "example.svg").exists())
        self.save_manifest.assert_called_once_with(upstream_directory, self.library)
        self.generate_thumbnails.assert_called_once_with(
            upstream_directory,
            self.root / "thumbnails" / "libraries" / self.library["id"],
        )

    def test_existing_repository_pulls_without_rebuilding_existing_thumbnails(self):
        upstream_directory = self.root / "libraries" / "hd-icons"
        (upstream_directory / "svg").mkdir(parents=True)
        (upstream_directory / "svg" / "example.svg").write_text(
            "<svg></svg>",
            encoding="utf-8",
        )
        thumbnail_root = (
            self.root / "thumbnails" / "libraries" / self.library["id"]
        )
        thumbnail_root.mkdir(parents=True)
        completed = sync_module.subprocess.CompletedProcess(
            [],
            0,
            "Already up to date.\n",
            "",
        )

        with (
            mock.patch.object(sync_module, "is_git_repository", return_value=True),
            mock.patch.object(
                sync_module,
                "run_git_command",
                return_value=completed,
            ) as run_git,
        ):
            result = self.service.sync_now()

        self.assertTrue(result["success"])
        self.assertFalse(result["updated"])
        self.assertEqual(
            run_git.call_args.args[0],
            ["git", "-C", str(upstream_directory), "pull"],
        )
        self.generate_thumbnails.assert_not_called()

    def test_git_timeout_escalates_to_sigkill_after_grace_period(self):
        command = ["git", "clone", self.library["link"], "/tmp/library"]

        class FakeProcess:
            pid = 4321
            returncode = 0

            def __init__(inner_self):
                inner_self.wait_calls = []

            def communicate(inner_self, timeout):
                return "late result", ""

            def wait(inner_self, timeout=None):
                inner_self.wait_calls.append(timeout)
                if timeout is not None:
                    raise sync_module.subprocess.TimeoutExpired(command, timeout)
                return -sync_module.signal.SIGKILL

        process = FakeProcess()
        with (
            mock.patch.object(
                sync_module.subprocess,
                "Popen",
                return_value=process,
            ),
            mock.patch.object(
                sync_module.time,
                "monotonic",
                return_value=100.0,
            ),
            mock.patch.object(sync_module.os, "killpg") as kill_process_group,
        ):
            result = sync_module.run_git_command(
                command,
                "a13f",
                "clone",
                100.0,
                self.service._logger,
                timeout_seconds=0,
                terminate_grace_seconds=5,
            )

        self.assertEqual(result.returncode, 124)
        self.assertEqual(process.wait_calls, [5, None])
        self.assertEqual(
            kill_process_group.call_args_list,
            [
                mock.call(4321, sync_module.signal.SIGTERM),
                mock.call(4321, sync_module.signal.SIGKILL),
            ],
        )


if __name__ == "__main__":
    unittest.main()
