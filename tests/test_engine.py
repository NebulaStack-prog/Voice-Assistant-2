import unittest
from unittest.mock import patch
from nesty.editor.engine import run, Bandit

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
        with patch("nesty.editor.engine.random.random", return_value=0.9):
            self.assertEqual(b.choose(), 2)

class LanguageUpdateTests(unittest.TestCase):
    def test_arithmetic(self):
        self.assertEqual(run("set x to 20\nsubtract 2 from x\nmultiply x by 3\ndivide x by 4\nmod x by 5\nprint x"), "3")
    def test_condition(self):
        self.assertEqual(run('set x to 2\nif x greater than 3\nprint "yes"\nelse\nprint "no"\nend if'), "no")
    def test_while(self):
        self.assertEqual(run("set x to 0\nwhile x less than 3\nadd 1 to x\nprint x\nend while"), "1\n2\n3")
    def test_variable_repeat(self):
        self.assertEqual(run("set n to 2\nrepeat n times\nprint 7\nend repeat"), "7\n7")
    def test_limits(self):
        for source in ("set x to 1\ndivide x by 0", "while 1 equal to 1\nend while", "repeat -1 times\nend repeat"):
            with self.assertRaises(ValueError):
                run(source)

if __name__ == "__main__":
    unittest.main()
