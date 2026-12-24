import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from nesty.academy.mission import Mission, STAGES, check, completed
from nesty.academy.study import Study
from nesty.academy.curriculum import CATALOG
from nesty.window import Window

K = Qt.Key


class MissionTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Window(QSettings(tmp.name+"/m.ini", QSettings.Format.IniFormat))
        self.w.silent.setChecked(True)
        self.addCleanup(self.w.close)

    def start(self):
        self.d = Mission(self.w)
        self.addCleanup(self.d.reject)
        self.d.show()
        self.d.activateWindow()
        self.app.processEvents()

    def key(self, k=K.Key_Return):
        QTest.keyClick(self.app.focusWidget(), k)
        self.app.processEvents()

    def test_keyboard_and_replay(self):
        before = self.w.editor.toPlainText()
        self.start()
        self.key()
        self.assertIn("клиент", self.d.feedback.text())
        self.key(K.Key_F3)
        self.assertEqual(self.d.feedback.text(), STAGES[0].hint)
        for i, answer in enumerate([1, 2, 0, "cat index.html", 1,
                                    "http://localhost:8080", "http://127.0.0.1:9000", 1]):
            self.assertEqual(self.d.index, i)
            if isinstance(answer, str):
                self.assertTrue(self.d.entry.hasFocus())
                self.d.entry.setText(answer)
            else:
                for _ in range(answer):
                    self.key(K.Key_Tab)
            self.key()
            self.assertTrue(self.d.pending)
            self.assertTrue(completed(self.w.preferences, i))
            self.key()
        self.assertFalse(self.d.isVisible())
        self.assertEqual(self.w.editor.toPlainText(), before)
        self.w.preferences.select("Другой ученик")
        self.assertFalse(completed(self.w.preferences, 0))

    def test_input(self):
        for value in ["cat other", "cat index.html; exit", "echo x"]:
            self.assertTrue(check(3, value))
        self.assertTrue(check(5, "http://localhost:8080.example.org"))
        self.assertTrue(check(6, "http://localhost:8080"))
        self.assertFalse(check(5, "http://127.0.0.1:8080/index.html"))

    def test_switch_and_return(self):
        d = Study(self.w)
        self.addCleanup(d.accept)
        d.show_map()
        d.show()
        d.activateWindow()
        self.app.processEvents()
        r = d.route
        QTest.keyClick(r.resume, K.Key_0, Qt.KeyboardModifier.AltModifier)
        self.assertTrue(r.courses.checkedButton().hasFocus())
        self.key(K.Key_Down)
        self.key(K.Key_Return)
        self.assertEqual(len(r.nodes), len(STAGES))
        def solve():
            m = self.app.activeModalWidget()
            m.buttons[1].click()
            m.reject()
        QTimer.singleShot(30, solve)
        r.nodes[0].click()
        self.assertEqual(r.index, 1)
        self.assertTrue(r.nodes[0].done)
        r.courses.button(0).click()
        self.assertEqual(len(r.nodes), 20)
        r.courses.button(1).click()
        self.assertEqual(r.index, 1)
        self.assertEqual(d.bar.value(), 1)

    def test_short_narration(self):
        d = Study(self.w)
        self.addCleanup(d.accept)
        d.show()
        self.w.narrate.setChecked(True)
        self.app.processEvents()
        with patch.object(self.w, "say") as say:
            items = [t for t in CATALOG if t.kind == "predict"]
            for t in items[:2]:
                d.jump(t)
                self.app.processEvents()
            short = say.call_args.args[0]
            self.assertNotIn("Что выведет", short)
            self.assertNotIn("Контрол", short)
            self.assertTrue(short.strip())
            d.repeat()
            self.assertIn("Что выведет", say.call_args.args[0])
