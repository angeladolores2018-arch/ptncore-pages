from __future__ import annotations

import json
import tempfile
import unittest
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(THIS_DIR))

from ptn_agent_foundry.allowlist import load_allowlist


class TestAllowlist(unittest.TestCase):
    def test_load_allowlist_falls_back(self) -> None:
        self.assertIn("tools", load_allowlist(None))

    def test_load_allowlist_reads_tools(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "allowlist.json"
            p.write_text(json.dumps({"tools": ["a", "b", "a"]}), encoding="utf-8")
            data = load_allowlist(p)
            self.assertEqual(data["tools"], ["a", "b"])
