import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import random
import tempfile
import unittest

from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from nesty.academy.study import Study
from nesty.academy.curriculum import Progress, CATALOG
from nesty.window import Window
from nesty.rl.agents import Agent, METHODS
from nesty.rl.practice import Practice, candidates, LIMIT
from research.experiment import trial, ARMS


class Algorithms(unittest.TestCase):
    def test_updates(self):
        for method in METHODS:
            a = Agent(method, random.Random(7))
            for reward in (1, 0):
                a.learn("s","next",reward)
            self.assertAlmostEqual(a.row("s","next")[1], .21 if method == "q" else .5)
            self.assertEqual(a.choose("s", ["next"]), "next")
        a.row("t","review")[1] = 2
        a.learn("s", "stretch", 1, "t", ["review"])
        self.assertAlmostEqual(a.row("s", "stretch")[1], .84)

    def test_all_done(self):
        records = {t.key:[1,1,1,2,1] for t in CATALOG}
        self.assertEqual(list(candidates(records,set(),3)[1]), ["review"])

    def test_simulation(self):
        starts = set()
        for method in ARMS:
            row, curve = trial(9, method)
            self.assertEqual((row, curve), trial(9, method))
            starts.add(curve[0])
            self.assertLess(curve[-1], curve[-2])
        self.assertEqual(len(starts), 1)


class SmartUI(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.w = Window(QSettings(folder.name+"/smart.ini", QSettings.Format.IniFormat))
        self.w.silent.setChecked(True)
        self.addCleanup(self.w.close)

    def dialog(self, mode="smart"):
        d = Study(self.w, mode)
        self.addCleanup(d.accept)
        d.show()
        d.activateWindow()
        self.app.processEvents()
        return d

    def test_five_tasks(self):
        prefs = self.w.preferences
        prefs.setValue("course/last","io-2")
        d = self.dialog()
        d.hint()
        for i in range(LIMIT):
            self.assertEqual(len(d.smart.seen), i+1)
            d.entry.setPlainText(d.task.solution.split("|")[0])
            d.check()
            self.assertTrue(d.passed)
            d.advance()
        self.assertTrue(d.practice_finished)
        self.assertEqual(d.smart.results, [0,1,1,1,1])
        self.assertIn("4 из 5", d.feedback.toPlainText())
        self.assertEqual(prefs.value("course/last"), "io-2")
        self.assertEqual(Practice(Progress(prefs)).agent.table, d.smart.agent.table)
        prefs.select("Другой")
        self.assertFalse(Practice(Progress(prefs)).agent.table)
        prefs.select("Основной")
        d.check()
        self.assertEqual(d.next_mode, "continue")

    def test_retry_and_skip(self):
        d = self.dialog()
        d.entry.setPlainText("вывод")
        d.check()
        d.entry.setPlainText("ввод")
        d.check()
        self.assertEqual(d.smart.results,[0])
        self.assertAlmostEqual(d.smart.agent.row("start", "next")[1], .15)
        d.advance()
        d.advance()
        self.assertEqual(d.smart.results,[0,None])
        self.assertEqual(sum(r[0] for r in d.smart.agent.table.values()),1)
        d.reject()
        self.assertEqual(d.next_mode, "continue")

    def test_map(self):
        d = self.dialog("continue")
        d.show_map()
        self.app.processEvents()
        d.route.courses.button(1).click()
        self.assertFalse(d.route.smart_button.isVisible())
        d.route.courses.button(0).click()
        self.assertTrue(d.route.smart_button.isVisible())
        QTest.keyClick(d.route.resume, Qt.Key.Key_U, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(d.next_mode, "smart")

    def test_map_roundtrip(self):
        from unittest.mock import patch
        visited = []

        def drive(d, owner):
            d.show()
            self.app.processEvents()
            visited.append(bool(d.smart))
            if len(visited) == 1:
                d.route.smart_button.click()
            elif len(visited) == 2:
                d.entry.setPlainText("черновик")
                d.reject()
            else:
                d.accept()

        with patch("nesty.window.run_window", side_effect=drive):
            self.w.study()
        self.assertEqual(visited, [False, True, False])
        self.assertEqual(self.w.preferences.value("answers/io-0"), "черновик")
