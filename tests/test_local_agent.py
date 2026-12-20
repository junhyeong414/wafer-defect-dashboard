"""Offline tests for the Windows bootstrapper. Never fetch models or start real servers."""
from contextlib import closing
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import local_agent as launcher


class LauncherTests(unittest.TestCase):
    def setUp(self):
        cache = TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.root = Path(cache.name)
        self.path = self.root / "test.gguf"
        self.url = "https://example.invalid/model"
        self.digest = sha256(b"sample").hexdigest()
        patcher = patch.object(launcher, "CACHE", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_local_env_isolated(self):
        with patch.dict(os.environ, {"RENDER": "1", "OPENAI_API_KEY": "x", "VITE_API_BASE": "remote",
                                     "AGENT_PROVIDER": "openai", "AGENT_ACCESS_CODES": "x",
                                     "LLAMA_ARG_HOST": "0.0.0.0"}):
            child = launcher.local_env()
            self.assertEqual((child["AGENT_PROVIDER"], child["LOCAL_MODEL"]), ("local", "qwen"))
            self.assertFalse(set(child) & {"RENDER", "OPENAI_API_KEY", "VITE_API_BASE",
                                           "AGENT_ACCESS_CODES", "LLAMA_ARG_HOST"})
            self.assertEqual(os.environ["AGENT_PROVIDER"], "openai")

    @patch("urllib.request.urlopen")
    def test_no_network_on_start_or_overwrite_on_setup(self, fetch):
        with self.assertRaises(RuntimeError):
            launcher.asset(self.path, self.url, self.digest, False)
        self.path.write_bytes(b"existing")
        with self.assertRaisesRegex(RuntimeError, "SHA-256"):
            launcher.asset(self.path, self.url, self.digest, True)
        self.assertEqual(self.path.read_bytes(), b"existing")
        fetch.assert_not_called()

    @patch("urllib.request.urlopen")
    def test_download_is_published_only_after_verification(self, fetch):
        for data in (b"partial", b"sample"):
            stream = BytesIO(data)
            stream.url = self.url
            fetch.return_value = closing(stream)
            if data == b"partial":
                with self.assertRaises(RuntimeError):
                    launcher.asset(self.path, self.url, self.digest, True)
                self.assertEqual(list(self.root.iterdir()), [])
            else:
                launcher.asset(self.path, self.url, self.digest, True)
                launcher.asset(self.path, self.url, self.digest, False)
                self.assertEqual(self.path.read_bytes(), data)
        self.assertEqual(fetch.call_count, 2)
