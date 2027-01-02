import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_upstream_parity


class UpstreamParityTests(unittest.TestCase):
    def test_repo_passes_upstream_parity_guard(self):
        errors = check_upstream_parity.check_parity(ROOT)
        self.assertEqual(errors, [], "\n".join(errors))


if __name__ == "__main__":
    unittest.main()
