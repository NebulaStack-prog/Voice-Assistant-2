import unittest
from unittest.mock import patch
from engine import run, Bandit

class EngineTests(unittest.TestCase):
    def test_sum(self):
        self.assertEqual(run("set s to 0\nset i to 1\nrepeat 10 times\nadd i to s\nadd 1 to i\nend repeat\nprint s"), "55")
    def test_nested(self):
        self.assertEqual(run("set x to 0\nrepeat 2 times\nrepeat 3 times\nadd 2 to x\nend repeat\nend repeat\nprint x"), "12")
    def test_negative(self):
        self.assertEqual(run("set x to -5\nadd 2 to x\nprint x"), "-3")
    def test_errors(self):
        for source in ("print x", "end repeat", "repeat 2 times", "unknown", "repeat 9999 times\nprint 1\nend repeat", "\n".join(["print 1"]*201)):
            with self.subTest(source=source[:40]), self.assertRaises(ValueError):
                run(source)
    def test_empty(self):
        self.assertEqual(run(""), "")

class BanditTests(unittest.TestCase):
    def test_average(self):
        b = Bandit()
        b.update(1, 1)
        b.update(1, -1)
        self.assertEqual(b.n[1], 2)
        self.assertEqual(b.q[1], 0)
    def test_exploitation(self):
        b = Bandit()
        b.update(2, 1)
        with patch("engine.random.random", return_value=0.9):
            self.assertEqual(b.choose(), 2)

if __name__ == "__main__":
    unittest.main()
