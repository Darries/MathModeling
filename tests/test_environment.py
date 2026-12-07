"""Smoke test for the project Python interpreter, without external dependencies."""
import sys
import unittest


class EnvironmentTest(unittest.TestCase):
    def test_supported_python(self):
        self.assertGreaterEqual(sys.version_info[:2], (3, 11))


if __name__ == "__main__":
    unittest.main()
