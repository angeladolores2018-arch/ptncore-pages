from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class TestAethonGatewaySmoke(unittest.TestCase):
    def test_smoke_fails_when_preferred_empty(self) -> None:
        ptn_core = Path(__file__).resolve().parents[2]
        script = ptn_core / "PTN_ECON_AI" / "aethon_gateway.py"
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / "aethon_gateway.json"
            cfg.write_text(
                json.dumps(
                    {
                        "base": "http://127.0.0.1:5680",
                        "preferred_pack_path": "",
                        "post_paths": ["/pack"],
                        "discovered_at_utc": "2000-01-01T00:00:00Z",
                        "source": "test",
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            p = subprocess.run(
                [sys.executable, str(script), "smoke", "--config", str(cfg)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            self.assertNotEqual(p.returncode, 0)

    def test_smoke_passes_when_valid(self) -> None:
        ptn_core = Path(__file__).resolve().parents[2]
        script = ptn_core / "PTN_ECON_AI" / "aethon_gateway.py"
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / "aethon_gateway.json"
            cfg.write_text(
                json.dumps(
                    {
                        "base": "http://127.0.0.1:5680",
                        "preferred_pack_path": "/pack",
                        "post_paths": ["/pack", "/ptn"],
                        "discovered_at_utc": "2000-01-01T00:00:00Z",
                        "source": "test",
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            p = subprocess.run(
                [sys.executable, str(script), "smoke", "--config", str(cfg)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            self.assertEqual(p.returncode, 0, msg=p.stderr)

