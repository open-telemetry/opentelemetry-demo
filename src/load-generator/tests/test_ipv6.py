# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
ENTRYPOINT = Path(__file__).resolve().parents[1] / "entrypoint.sh"


def _find_sh():
    sh = shutil.which("sh")
    if sh:
        return sh
    for candidate in (
        Path(r"C:\Program Files\Git\bin\sh.exe"),
        Path(r"C:\Program Files\Git\usr\bin\sh.exe"),
    ):
        if candidate.exists():
            return str(candidate)
    return None


SH = _find_sh()


class EntrypointBindTest(unittest.TestCase):
    """Runs entrypoint.sh with a fake `locust` binary that echoes the
    LOCUST_WEB_HOST it received, for each IPV6_ENABLED state."""

    def _run_entrypoint(self, env):
        with tempfile.TemporaryDirectory() as tmp:
            fake_locust = Path(tmp) / "locust"
            fake_locust.write_text('#!/bin/sh\necho "WEB_HOST=$LOCUST_WEB_HOST"\n')
            full_env = dict(os.environ)
            full_env.pop("LOCUST_WEB_HOST", None)
            full_env.update(env)
            full_env["PATH"] = tmp + os.pathsep + full_env["PATH"]
            result = subprocess.run(
                [SH, str(ENTRYPOINT)],
                env=full_env,
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout.strip()

    @unittest.skipUnless(SH, "requires a POSIX shell")
    def test_ipv4_default(self):
        self.assertEqual(
            self._run_entrypoint({"IPV6_ENABLED": "false"}), "WEB_HOST=0.0.0.0"
        )

    @unittest.skipUnless(SH, "requires a POSIX shell")
    def test_ipv4_when_unset(self):
        self.assertEqual(self._run_entrypoint({}), "WEB_HOST=0.0.0.0")

    @unittest.skipUnless(SH, "requires a POSIX shell")
    def test_ipv6_binds_dual_stack(self):
        self.assertEqual(
            self._run_entrypoint({"IPV6_ENABLED": "true"}), "WEB_HOST=::"
        )

    @unittest.skipUnless(SH, "requires a POSIX shell")
    def test_explicit_web_host_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_locust = Path(tmp) / "locust"
            fake_locust.write_text('#!/bin/sh\necho "WEB_HOST=$LOCUST_WEB_HOST"\n')
            env = dict(os.environ)
            env.pop("LOCUST_WEB_HOST", None)
            env.update(
                {"IPV6_ENABLED": "true", "LOCUST_WEB_HOST": "127.0.0.1"}
            )
            env["PATH"] = tmp + os.pathsep + env["PATH"]
            result = subprocess.run(
                [SH, str(ENTRYPOINT)],
                env=env,
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "WEB_HOST=127.0.0.1")


class ComposeIpv6ConfigTest(unittest.TestCase):
    """Static checks that the Compose files wire IPV6_ENABLED through to the
    network and to the load-generator container."""

    @classmethod
    def setUpClass(cls):
        try:
            import yaml
        except ImportError:
            raise unittest.SkipTest("PyYAML not installed")
        cls.yaml = yaml
        cls.compose = yaml.safe_load(
            (REPO_ROOT / "compose.yaml").read_text(encoding="utf-8")
        )
        cls.profiling = yaml.safe_load(
            (REPO_ROOT / "compose.profiling.yaml").read_text(encoding="utf-8")
        )

    def test_default_network_has_ipv6_flag(self):
        for name, doc in (("compose.yaml", self.compose), ("compose.profiling.yaml", self.profiling)):
            network = doc["networks"]["default"]
            self.assertEqual(
                network.get("enable_ipv6"),
                "${IPV6_ENABLED:-false}",
                f"{name} networks.default.enable_ipv6",
            )

    def test_load_generator_receives_ipv6_flag(self):
        env = self.compose["services"]["load-generator"]["environment"]
        self.assertIn("IPV6_ENABLED", env)

    def test_load_generator_has_no_ipv4_only_web_host_override(self):
        env = self.compose["services"]["load-generator"]["environment"]
        self.assertFalse(
            any(str(e).startswith("LOCUST_WEB_HOST=") for e in env),
            "LOCUST_WEB_HOST must not be hardcoded; entrypoint.sh derives it "
            "from IPV6_ENABLED",
        )

    def test_envoy_upstream_uses_service_hostname(self):
        template = (REPO_ROOT / "src/frontend-proxy/envoy.tmpl.yaml").read_text(
            encoding="utf-8"
        )
        self.assertIn("address: ${LOCUST_WEB_HOST}", template)
        env = (REPO_ROOT / ".env").read_text(encoding="utf-8")
        self.assertRegex(env, r"(?m)^LOCUST_WEB_HOST=load-generator$")


if __name__ == "__main__":
    unittest.main()
