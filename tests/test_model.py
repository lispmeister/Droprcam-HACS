"""Model gating: the default and Dropcam HD keep the upstream behavior."""

import ast
import unittest
from pathlib import Path

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "droprcam"


class Entry:
    def __init__(self, data=None, options=None):
        self.data = data or {}
        self.options = options or {}


class ModelTests(unittest.TestCase):
    def setUp(self):
        from custom_components.droprcam import const

        self.const = const

    def test_missing_model_is_not_pro_v3(self):
        self.assertFalse(self.const.is_pro_v3(Entry({"ip_address": "192.0.2.1"})))

    def test_hd_model_is_not_pro_v3(self):
        self.assertFalse(self.const.is_pro_v3(Entry({"model": "hd"})))

    def test_pro_v3_model_in_data_or_options(self):
        self.assertTrue(self.const.is_pro_v3(Entry({"model": "pro_v3"})))
        self.assertTrue(self.const.is_pro_v3(Entry({"model": "hd"}, {"model": "pro_v3"})))
        self.assertFalse(self.const.is_pro_v3(Entry({"model": "pro_v3"}, {"model": "hd"})))

    def test_default_platforms_do_not_import_go2rtc(self):
        for name in ("__init__.py", "camera.py", "light.py", "switch.py", "config_flow.py"):
            source = (COMPONENT / name).read_text()
            tree = ast.parse(source)
            for node in tree.body:
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    module = getattr(node, "module", "") or ""
                    names = [alias.name for alias in node.names]
                    self.assertNotIn("go2rtc", module, name)
                    self.assertFalse(any("go2rtc" in n for n in names), name)


if __name__ == "__main__":
    unittest.main()
