import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from nesty.academy.mission import Mission, KEY, check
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

    def test_keyboard_resume_and_replay(self):
        before = self.w.editor.toPlainText()
        self.start()
        self.key()
        self.assertIn("ls", self.d.feedback.text())
        self.key(K.Key_Tab)
        self.key()
        self.key()
        self.assertTrue(self.d.entry.hasFocus())
        self.key(K.Key_F3)
        self.assertIn("8000", self.d.feedback.text())
        self.key(K.Key_Escape)
        self.start()
        self.assertEqual(self.d.index, 1)
        self.d.entry.setText("8000 + 80")
        self.key()
        self.assertTrue(self.d.pending)
        self.key()
        self.key(K.Key_Tab)
        self.key(K.Key_Tab)
        self.key()
        self.key()
        self.d.entry.setText("http://127.0.0.1:8000")
        self.key()
        self.assertEqual(self.d.index, 3)
        self.d.entry.setText("http://localhost:8080")
        self.key()
        self.key()
        QTest.keyClick(self.app.focusWidget(), K.Key_C, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.w.preferences.value(KEY), 5)
        self.key(K.Key_F3)
        self.assertEqual(self.d.index, 0)
        self.assertEqual(self.w.editor.toPlainText(), before)

    def test_bounded_input(self):
        with patch("nesty.academy.mission.run") as engine:
            for answer in ["8080", "open('test')", "2**9000", "0;print(8080)"]:
                self.assertTrue(check(1, answer))
            engine.assert_not_called()
        self.assertTrue(check(1, "8000-80"))
        self.assertTrue(check(3, "http://localhost:8080.example.org"))
        self.assertFalse(check(3, "http://127.0.0.1:8080/index.html"))

    def test_profile_and_course(self):
        self.w.preferences.setValue(KEY, 5)
        self.start()
        self.key()
        self.assertTrue(self.d.course_requested)
        self.w.preferences.select("Другой ученик")
        self.start()
        self.assertEqual(self.d.index, 0)
