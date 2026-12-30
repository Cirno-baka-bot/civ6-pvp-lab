"""本地虚拟机入口的离线测试，不实际启动 WSL。"""
import json
import subprocess
from unittest import TestCase
from unittest.mock import patch

from client import vm_check


class VmCheckTests(TestCase):
    def test_low_memory_skips_wsl(self) -> None:
        with patch.object(vm_check, "_check_memory", side_effect=RuntimeError("low memory")), \
             patch.object(subprocess, "run") as launch:
            with self.assertRaisesRegex(RuntimeError, "low memory"):
                vm_check.run()
            launch.assert_not_called()

    def test_permissions_and_outputs_checked(self) -> None:
        valid = {"uid": 65534, "cpu_count": 1, "nice": 15, "examples": vm_check._EXPECTED}
        with patch.object(vm_check, "_check_memory"), patch.object(subprocess, "run") as launch:
            for edit in ({"uid": 0}, {"cpu_count": 2}, {"nice": 0}, {"examples": {}}):
                launch.return_value = subprocess.CompletedProcess([], 0, json.dumps(valid | edit).encode())
                with self.assertRaises(ValueError):
                    vm_check.run()
            launch.return_value = subprocess.CompletedProcess([], 0, json.dumps(valid).encode())
            self.assertEqual(vm_check.run()["guest"], "PvPLab-Calc")
            self.assertIn("nobody", launch.call_args.args[0])
            self.assertNotIn("root", launch.call_args.args[0])
            self.assertIn("--as=134217728", launch.call_args.args[0])
            self.assertEqual(launch.call_args.kwargs["timeout"], 30)

    def test_guest_failure_cannot_be_reported_as_success(self) -> None:
        failure = subprocess.CompletedProcess([], 124, b"", b"timeout")
        with patch.object(vm_check, "_check_memory"), patch.object(subprocess, "run", return_value=failure):
            with self.assertRaisesRegex(RuntimeError, "124"):
                vm_check.run()
