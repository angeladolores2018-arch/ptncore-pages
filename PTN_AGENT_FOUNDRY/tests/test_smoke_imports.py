from __future__ import annotations

import unittest
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(THIS_DIR))

from ptn_agent_foundry.smoke import run_smoke


class TestSmokeImports(unittest.TestCase):
    def test_smoke_runs(self) -> None:
        # Use the real repo structure when available.
        # This test is offline and should not require FastAPI installed.
        ptn_core = Path(__file__).resolve().parents[2]
        report = run_smoke(ptn_core=ptn_core)
        self.assertIn("python", report)
        self.assertIn("data_governance", report)
