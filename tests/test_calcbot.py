import importlib.metadata
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from errbot.utils import entry_point_plugins, find_roots

from calcbot.calcbot import resolve_qalc_path

pytest_plugins = ["errbot.backends.test"]


class TestPackaging:
    def test_entry_point_registered(self):
        eps = importlib.metadata.entry_points(group="errbot.plugins")
        names = [ep.name for ep in eps]
        assert "calcbot" in names

        ep = next(ep for ep in eps if ep.name == "calcbot")
        plugin_cls = ep.load()
        assert plugin_cls.__name__ == "CalcBot"

    def test_entry_point_discovers_plug_file(self):
        paths = entry_point_plugins("errbot.plugins")
        plug_files = [Path(p) / "calcbot.plug" for p in paths if (Path(p) / "calcbot.plug").exists()]
        assert plug_files, "Expected calcbot.plug to be discoverable via errbot.plugins entry point"

    def test_repo_root_discovers_plug_file(self):
        repo_root = Path(__file__).resolve().parent.parent
        roots = find_roots(str(repo_root))
        expected = str(repo_root / "src" / "calcbot")
        assert expected in roots


class TestHelpers:
    def test_resolve_qalc_path_from_env_file(self, tmp_path, monkeypatch):
        fake_qalc = tmp_path / "qalc"
        fake_qalc.write_text("#!/bin/sh\n")
        monkeypatch.setenv("QALC_PATH", str(fake_qalc))
        assert resolve_qalc_path() == str(fake_qalc)

    def test_resolve_qalc_path_from_env_command_name(self, monkeypatch):
        monkeypatch.setenv("QALC_PATH", "custom-qalc")
        with patch("shutil.which", return_value="/opt/bin/custom-qalc") as mock_which:
            assert resolve_qalc_path() == "/opt/bin/custom-qalc"
        mock_which.assert_called_once_with("custom-qalc")

    def test_resolve_qalc_path_from_env_missing(self, monkeypatch):
        monkeypatch.setenv("QALC_PATH", "/nonexistent/path/qalc")
        with patch("shutil.which", return_value=None):
            assert resolve_qalc_path() is None

    def test_resolve_qalc_path_from_path(self, monkeypatch):
        monkeypatch.delenv("QALC_PATH", raising=False)
        with patch("shutil.which", return_value="/usr/local/bin/qalc"):
            assert resolve_qalc_path() == "/usr/local/bin/qalc"

    def test_resolve_qalc_path_fallback_default(self, monkeypatch):
        monkeypatch.delenv("QALC_PATH", raising=False)
        with patch("shutil.which", return_value=None), patch("os.path.isfile", return_value=True):
            assert resolve_qalc_path() == "/usr/bin/qalc"

    def test_resolve_qalc_path_missing_everywhere(self, monkeypatch):
        monkeypatch.delenv("QALC_PATH", raising=False)
        with patch("shutil.which", return_value=None), patch("os.path.isfile", return_value=False):
            assert resolve_qalc_path() is None


class TestCalcBotCommands:
    def _plugin_module(self, testbot):
        plugin = testbot.bot.plugin_manager.plugins["CalcBot"]
        return plugin, sys.modules[plugin.__class__.__module__]

    def test_plugin_loads_and_shows_in_status(self, testbot):
        testbot.push_message("!status plugins")
        assert "CalcBot" in testbot.pop_message()

    @pytest.mark.parametrize(
        ("expression", "stdout", "expected"),
        [
            ("5+2", "7\n", "7"),
            ("2x²-x-1=0", "x = 1 or x = -0.5\n", "x = 1 or x = -0.5"),
            ("5 in² = x cm²", "x ≈ 32.258000\n", "x ≈ 32.258000"),
        ],
    )
    def test_calc_command(self, testbot, expression, stdout, expected):
        _, mod = self._plugin_module(testbot)
        completed = subprocess.CompletedProcess(
            args=["/usr/bin/qalc", "-t", expression],
            returncode=0,
            stdout=stdout,
            stderr="",
        )
        with (
            patch.object(mod, "resolve_qalc_path", return_value="/usr/bin/qalc"),
            patch("subprocess.run", return_value=completed) as mock_run,
        ):
            testbot.push_message(f"!calc {expression}")
            response = testbot.pop_message()

        mock_run.assert_called_once()
        assert mock_run.call_args[0][0] == ["/usr/bin/qalc", "-t", expression]
        assert response == expected

    def test_calc_empty_expression(self, testbot):
        testbot.push_message("!calc")
        assert "Please give me an expression to solve." in testbot.pop_message()

    def test_calc_missing_qalc_binary(self, testbot):
        _, mod = self._plugin_module(testbot)
        with patch.object(mod, "resolve_qalc_path", return_value=None):
            testbot.push_message("!calc 5+2")
            response = testbot.pop_message()

        assert "requires libqalculate" in response
        assert "QALC_PATH" in response

    def test_calc_timeout(self, testbot):
        _, mod = self._plugin_module(testbot)
        with (
            patch.object(mod, "resolve_qalc_path", return_value="/usr/bin/qalc"),
            patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="qalc", timeout=10)),
        ):
            testbot.push_message("!calc 2^99999999")
            response = testbot.pop_message()

        assert "calculation timed out" in response

    def test_calc_os_error(self, testbot):
        _, mod = self._plugin_module(testbot)
        with (
            patch.object(mod, "resolve_qalc_path", return_value="/usr/bin/qalc"),
            patch("subprocess.run", side_effect=OSError("Permission denied")),
        ):
            testbot.push_message("!calc 5+2")
            response = testbot.pop_message()

        assert "failed to run qalc" in response
        assert "Permission denied" in response

    def test_calc_stderr_output(self, testbot):
        _, mod = self._plugin_module(testbot)
        completed = subprocess.CompletedProcess(
            args=["/usr/bin/qalc", "-t", "bad"],
            returncode=1,
            stdout="",
            stderr="error: invalid expression\n",
        )
        with (
            patch.object(mod, "resolve_qalc_path", return_value="/usr/bin/qalc"),
            patch("subprocess.run", return_value=completed),
        ):
            testbot.push_message("!calc bad")
            response = testbot.pop_message()

        assert response == "ERROR: error: invalid expression"

    def test_calc_nonzero_exit_without_output(self, testbot):
        _, mod = self._plugin_module(testbot)
        completed = subprocess.CompletedProcess(
            args=["/usr/bin/qalc", "-t", "bad"],
            returncode=2,
            stdout="",
            stderr="",
        )
        with (
            patch.object(mod, "resolve_qalc_path", return_value="/usr/bin/qalc"),
            patch("subprocess.run", return_value=completed),
        ):
            testbot.push_message("!calc bad")
            response = testbot.pop_message()

        assert "exited with status 2" in response

    def test_calc_empty_output(self, testbot):
        _, mod = self._plugin_module(testbot)
        completed = subprocess.CompletedProcess(
            args=["/usr/bin/qalc", "-t", "empty"],
            returncode=0,
            stdout="",
            stderr="",
        )
        with (
            patch.object(mod, "resolve_qalc_path", return_value="/usr/bin/qalc"),
            patch("subprocess.run", return_value=completed),
        ):
            testbot.push_message("!calc empty")
            response = testbot.pop_message()

        assert response == "No result returned."
