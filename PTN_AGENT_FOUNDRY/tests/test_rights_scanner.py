from __future__ import annotations

import json
import tempfile
import unittest
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(THIS_DIR))

from ptn_agent_foundry.rights_scanner import scan_manifest


class TestRightsScanner(unittest.TestCase):
    def test_scan_manifest_counts_and_flags(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "manifest.jsonl"
            p.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "id": "ok1",
                                "source": "internal",
                                "license": "proprietary",
                                "consent": "explicit",
                                "pii": {"contains_pii": False},
                                "usage_scope": ["automation"],
                                "notes": "no pii here",
                            }
                        ),
                        json.dumps(
                            {
                                "id": "bad_license",
                                "source": "unknown",
                                "license": "???",
                                "consent": "none",
                                "pii": {"contains_pii": False},
                                "usage_scope": ["training"],
                                "notes": "contact me at test@example.com",
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            result = scan_manifest(p).report
            self.assertEqual(result["counts"]["entries"], 2)
            self.assertEqual(result["counts"]["parse_errors"], 0)
            self.assertEqual(result["counts"]["unknown_license_entries"], 1)
            self.assertGreaterEqual(result["counts"]["pii_pattern_hits"], 1)
            self.assertTrue(result["risk_flags"]["unknown_license_present"])
            self.assertTrue(result["risk_flags"]["pii_detected"])
