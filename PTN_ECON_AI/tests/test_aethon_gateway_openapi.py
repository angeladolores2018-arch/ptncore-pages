from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


def load_module():
    ptn_core = Path(__file__).resolve().parents[2]
    mod_path = ptn_core / "PTN_ECON_AI" / "aethon_gateway.py"
    spec = importlib.util.spec_from_file_location("aethon_gateway", str(mod_path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[attr-defined]
    return mod


class TestAethonGatewayOpenAPI(unittest.TestCase):
    def test_extract_post_paths_prioritizes_pack(self) -> None:
        mod = load_module()
        spec = {
            "openapi": "3.0.0",
            "paths": {
                "/health": {"get": {}},
                "/ptn": {"post": {}},
                "/pack": {"post": {}},
                "/v1/pack": {"post": {}},
                "/other": {"post": {}},
            },
        }
        paths = mod.extract_post_paths_from_openapi(spec)
        self.assertIn("/pack", paths)
        self.assertEqual(paths[0], "/pack")

    def test_extract_post_paths_empty_when_no_paths(self) -> None:
        mod = load_module()
        self.assertEqual(mod.extract_post_paths_from_openapi({"openapi": "3.0.0"}), [])

