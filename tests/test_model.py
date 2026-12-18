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

    def test_config_flow_defaults_to_hd(self):
        tree = ast.parse((COMPONENT / "config_flow.py").read_text())
        defaults = [
            kw.value.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "Optional"
            and node.args
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == "CONF_MODEL"
            for kw in node.keywords
            if kw.arg == "default" and isinstance(kw.value, ast.Name)
        ]
        self.assertEqual(defaults, ["MODEL_HD", "current_model"])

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
