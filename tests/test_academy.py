import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from nesty.academy.academy import Academy
from nesty.window import Window
from nesty.audio.voice import Listener


class AcademyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.settings = QSettings(os.path.join(folder.name, "test.ini"), QSettings.Format.IniFormat)
        self.w = Window(self.settings)
        self.addCleanup(self.w.close)
        self.addCleanup(self.w.editor.document().setModified, False)
        self.w.show()
        self.w.activateWindow()
        self.app.processEvents()

    def dialog(self):
        a = Academy(self.w)
        self.addCleanup(a.reject)
        a.show()
        a.activateWindow()
        self.app.processEvents()
        return a

    def test_welcome_once_then_manual(self):
        opened = []

        def dismiss():
            dialog = self.app.activeModalWidget()
            opened.append(isinstance(dialog, Academy))
            dialog.reject()

        QTimer.singleShot(20, dismiss)
        self.w.welcome()
        self.assertEqual(opened, [True])
        self.assertTrue(self.settings.value("academy/seen", type=bool))
        with patch.object(self.w, "academy") as show:
            self.w.welcome()
            show.assert_not_called()
        self.w.activateWindow()
        self.app.processEvents()
        QTimer.singleShot(20, dismiss)
        QTest.keyClick(self.w, Qt.Key.Key_H, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(opened, [True, True])

    def test_progress_cancel_and_resume(self):
        a = self.dialog()
        QTest.keyClick(a.next, Qt.Key.Key_Return)
        self.assertEqual(a.index, 1)
        a.proceed()
        self.assertFalse(a.passed)
        QTest.keyClick(a, Qt.Key.Key_E, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(a.passed)
        QTest.keyClick(a, Qt.Key.Key_Escape)
        self.assertFalse(a.isVisible())
        b = self.dialog()
        b.proceed()
        self.assertEqual(b.index, 2)
        b.advance()
        self.assertEqual(b.index, 3)
        self.assertEqual(b.done_ids, {"1"})
        b.show_lesson(1)
        self.assertFalse(b.passed)

    @patch.object(Listener, "start")
    def test_full_path_and_unchanged_program(self, start):
        self.w.new_file()
        self.w.editor.insertPlainText("print 123")
        self.w.execute()
        a = self.dialog()
        self.assertFalse(start.called)
        a.proceed()
        a.handle("Ctrl+E")
        a.proceed()
        a.handle("F8")
        a.worker.action = "editor"
        a.worker.finished.emit()
        a.proceed()
        a.handle("Ctrl+R")
        self.assertIn("5", a.message.text())
        a.proceed()
        a.handle("F9")
        a.worker.action = "set x to 5"
        a.worker.finished.emit()
        self.assertFalse(a.passed)
        a.proceed()
        self.assertTrue(a.passed)
        a.proceed()
        for i in range(3):
            a.handle("F7")
        self.assertIn("7", a.message.text())
        a.proceed()
        a.handle("Ctrl+D")
        a.handle("Ctrl+L")
        a.proceed()
        a.handle("Ctrl+M")
        a.handle("F8")
        self.assertTrue(a.worker.single_caption)
        a.worker.caption.emit("пример", True)
        a.worker.finished.emit()
        a.proceed()
        a.handle("F2")
        a.modes[1][0].setChecked(True)
        a.proceed()
        a.proceed()
        self.assertEqual(a.index, 9)
        self.assertEqual(len(a.done_ids), 8)
        a.proceed()
        self.assertTrue(self.w.large.isChecked())
        self.assertEqual(self.w.editor.toPlainText(), "print 123")
        self.assertTrue(self.w.editor.document().isModified())
        self.assertEqual(self.w.output.toPlainText(), "123")

    @patch.object(Listener, "start")
    def test_retry_or_cancel(self, start):
        a = self.dialog()
        a.show_lesson(2)
        a.handle("F8")
        a.handle("F8")
        a.worker.action = "editor"
        a.worker.finished.emit()
        self.assertFalse(a.passed)
        a.show_lesson(4)
        a.handle("F9")
        a.worker.action = "set y to 5"
        a.worker.finished.emit()
        a.proceed()
        self.assertFalse(a.passed)
        self.assertEqual(a.index, 4)

    def test_repeat_and_mute(self):
        a = self.dialog()
        with patch.object(a, "speak") as speak:
            QTest.keyClick(a, Qt.Key.Key_F1)
            speak.assert_called_once()
        a.narration.setChecked(False)
        a.reject()
        self.assertFalse(self.dialog().narration.isChecked())

    def test_large_prompt_in_compact_window(self):
        a = self.dialog()
        a.resize(510, 410)
        a.modes[1][0].setChecked(True)
        self.app.processEvents()
        for index in (0, 1, 4, 8):
            if index:
                a.show_lesson(index)
                if index == 8:
                    a.handle("F2")
                a.modes[1][0].setChecked(True)
            self.app.processEvents()
            self.assertGreaterEqual(a.task.height(), a.task.heightForWidth(a.task.width()))
