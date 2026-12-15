import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import unittest
from unittest.mock import patch
from PySide6.QtCore import Qt, QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QAccessible
from curriculum import CATALOG, Progress
from main import Window
from study import Study
from voice import Listener


class OfflineCourse(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.prefs = QSettings(d.name+"/Профиль.ini", QSettings.Format.IniFormat)
        self.w = Window(self.prefs)
        self.addCleanup(self.w.close)
        self.w.profile("reader")
        self.w.show()
        self.app.processEvents()

    def dialog(self):
        d = Study(self.w)
        self.addCleanup(d.reject)
        d.show()
        d.activateWindow()
        self.app.processEvents()
        return d

    def test_resume(self):
        d = self.dialog()
        d.jump(CATALOG[122])
        d.entry.insertPlainText("пока думаю")
        d.reject()
        new = self.dialog()
        self.assertEqual(new.task.key, CATALOG[122].key)
        self.assertEqual(new.entry.toPlainText(), "пока думаю")
        new.entry.setPlainText("ввод или вывод")
        new.check()
        self.assertNotIn(new.task.key, new.progress.records)

    @patch.object(Listener, "start", side_effect=AssertionError("microphone"))
    @patch("socket.socket.connect", side_effect=AssertionError("network"))
    def test_course_keyboard_only(self, network, mic):
        d = self.dialog()
        for i, t in enumerate(CATALOG):
            self.assertEqual(d.task.key, t.key)
            self.assertTrue(QAccessible.queryAccessibleInterface(d.entry).text(QAccessible.Text.Name))
            d.entry.selectAll()
            # Supply Unicode content as an input method would. All navigation uses the keyboard.
            d.entry.insertPlainText(t.solution.split("|")[0])
            QTest.keyClick(d.entry, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
            self.app.processEvents()
            self.assertTrue(d.passed, t.key)
            if i+1 < len(CATALOG):
                QTest.keyClick(d.feedback, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
                self.app.processEvents()
        self.assertEqual(len(Progress(self.prefs).records), len(CATALOG))
        network.assert_not_called()
        mic.assert_not_called()
