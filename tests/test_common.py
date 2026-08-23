import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path("skills/guiding-graduation-projects/scripts/common.py")
spec = importlib.util.spec_from_file_location("common_under_test", SCRIPT)
common = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(common)


class CommonWriteTests(unittest.TestCase):
    def test_precreated_fixed_temp_symlink_cannot_redirect_atomic_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "report.json"
            outside = root / "outside.json"
            outside.write_text("keep", encoding="utf-8")
            (root / "report.json.tmp").symlink_to(outside)

            common.write_data(target, {"valid": True})

            self.assertEqual(outside.read_text(encoding="utf-8"), "keep")
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"valid": True})


if __name__ == "__main__":
    unittest.main()
