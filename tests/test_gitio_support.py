"""strict_read_support probes the installed git; make_locator explains an unsupported git without leaking anything."""
import os
import stat
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from x3dray import gitio, locators  # noqa: E402


def fake_git(directory: str, accepts_flag: bool, version: str) -> None:
    path = os.path.join(directory, "git")
    flag = "exit 0" if accepts_flag else "echo 'unknown option: --no-lazy-fetch' >&2; exit 129"
    with open(path, "w") as fh:
        fh.write(f"#!/bin/sh\ncase \"$1\" in\n  --version) echo 'git version {version}'; exit 0;;\n  --no-lazy-fetch) {flag};;\nesac\nexit 1\n")
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)


class StrictReadSupportTests(unittest.TestCase):
    def setUp(self):
        gitio.strict_read_support.cache_clear()
        self.addCleanup(gitio.strict_read_support.cache_clear)

    def probe(self, accepts: bool, version: str) -> dict:
        with tempfile.TemporaryDirectory() as d:
            fake_git(d, accepts, version)
            with mock.patch.dict(os.environ, {"PATH": d + os.pathsep + os.environ.get("PATH", "")}):
                gitio.strict_read_support.cache_clear()
                return dict(gitio.strict_read_support())

    def test_a_git_that_rejects_the_flag_is_reported_unsupported_with_its_version(self):
        got = self.probe(False, "2.43.0")
        self.assertEqual(got, {"git_version": "2.43.0", "strict_object_reads": False, "min_git": "2.44"})

    def test_a_git_that_accepts_the_flag_is_reported_supported(self):
        got = self.probe(True, "2.44.1")
        self.assertTrue(got["strict_object_reads"])
        self.assertEqual(got["git_version"], "2.44.1")

    def test_the_probe_is_the_authority_not_the_version_string(self):
        # a distribution may backport the flag to an older-looking version
        self.assertTrue(self.probe(True, "2.39.5")["strict_object_reads"])

    def test_apple_style_version_suffixes_are_trimmed(self):
        self.assertEqual(self.probe(False, "2.39.5 (Apple Git-154)")["git_version"], "2.39.5")

    def test_missing_git_is_unsupported_and_does_not_raise(self):
        with mock.patch.dict(os.environ, {"PATH": ""}):
            gitio.strict_read_support.cache_clear()
            got = gitio.strict_read_support()
        self.assertFalse(got["strict_object_reads"])
        self.assertIsNone(got["git_version"])


class MakeLocatorMessageTests(unittest.TestCase):
    def failing_read(self, *a, **k):
        raise RuntimeError("local Git object read failed")

    def test_unsupported_git_gives_the_remedy_and_nothing_else(self):
        support = {"git_version": "2.43.0", "strict_object_reads": False, "min_git": "2.44"}
        with mock.patch.object(locators, "_read_source", self.failing_read), mock.patch.object(gitio, "strict_read_support", return_value=support):
            with self.assertRaises(ValueError) as cm:
                locators.make_locator("/secret/path", "repo", "a" * 40, "src/secret.py")
        msg = str(cm.exception)
        self.assertIn("2.43.0", msg)
        self.assertIn("2.44", msg)
        self.assertNotIn("secret", msg)
        self.assertNotIn("a" * 40, msg)
        self.assertIsNone(cm.exception.__cause__)

    def test_supported_git_keeps_the_original_terse_message(self):
        support = {"git_version": "2.45.0", "strict_object_reads": True, "min_git": "2.44"}
        with mock.patch.object(locators, "_read_source", self.failing_read), mock.patch.object(gitio, "strict_read_support", return_value=support):
            with self.assertRaises(ValueError) as cm:
                locators.make_locator("/x", "repo", "a" * 40, "f.py")
        self.assertEqual(str(cm.exception), "immutable local source is unavailable")


if __name__ == "__main__":
    unittest.main()
