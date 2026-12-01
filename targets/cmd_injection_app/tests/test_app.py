"""Tests for the demo app, run with: python -m unittest discover -s tests"""

import os
import subprocess
import sys
import unittest

APP = os.path.join(os.path.dirname(__file__), "..", "app.py")


def run_app(*args):
    return subprocess.run(
        [sys.executable, APP, *args], capture_output=True, text=True, timeout=20
    )


class NormalBehaviour(unittest.TestCase):
    def test_greet_says_hello(self):
        result = run_app("greet", "world")
        self.assertEqual(result.stdout.strip(), "Hello world")

    def test_banner(self):
        self.assertEqual(run_app("banner").stdout.strip(), "Welcome to the demo app")

    def test_shout(self):
        self.assertEqual(run_app("shout", "hi").stdout.strip(), "HI!")

    def test_no_arguments_prints_usage(self):
        self.assertEqual(run_app().returncode, 1)


class SecurityRegression(unittest.TestCase):
    def test_greet_treats_input_as_plain_text(self):
        # Fails on the vulnerable version: the `;` starts a second command.
        result = run_app("greet", "bob; echo INJECTED")
        self.assertEqual(result.stdout.strip(), "Hello bob; echo INJECTED")


if __name__ == "__main__":
    unittest.main()
