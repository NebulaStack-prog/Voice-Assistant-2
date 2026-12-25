from pathlib import Path
from unittest.mock import patch
import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect, QSettings, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from nesty.window import MOODS, Window, side_for


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.preferences = QSettings(
            os.path.join(folder.name, "test.ini"), QSettings.Format.IniFormat
        )
        self.w = Window(self.preferences)
        self.addCleanup(self.w.close)
        self.w.show()
        self.w.activateWindow()
        self.app.processEvents()

    def test_sizes_and_portrait(self):
        for width, height in [(1920, 1080), (1366, 728), (1080, 1920), (800, 600)]:
            side = side_for(QRect(0, 0, width, height))
            self.assertLessEqual(side, min(width, height))
            self.assertAlmostEqual(side**2 / (width * height), 0.25, delta=0.09)
        for side in (400, 540, 720):
            self.w.setFixedSize(side, side)
            self.app.processEvents()
            self.assertGreater(self.w.robot.height(), side / 2)
            self.assertEqual(self.w.grab().toImage().pixelColor(0, 0).alpha(), 0)

    def test_expressions_and_motion(self):
        self.w.motion.setChecked(False)
        self.assertFalse(self.w.robot.timer.isActive())
        self.assertFalse(self.preferences.value("motion", type=bool))
        frames = set()
        for state in MOODS:
            self.w.pose(state)
            frame = self.w.robot.grab().toImage()
            frames.add(bytes(frame.constBits()))
        self.assertEqual(len(frames), 7)
        self.w.idle.timeout.emit()
        self.assertEqual(self.w.robot.state, "sleep")
        self.w.escape()
        self.assertEqual(self.w.robot.state, "ready")

    def test_editor(self):
        w = self.w
        w.setFixedSize(400, 400)
        QTest.keyClick(w, Qt.Key.Key_R, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(w.output.toPlainText(), "55")
        self.assertEqual(w.robot.state, "happy")
        w.editor.setPlainText("print 2\nprint x")
        w.execute()
        self.app.processEvents()
        self.assertEqual(w.robot.state, "error")
        self.assertLessEqual(w.minimumSizeHint().width(), 400)
        self.assertTrue(w.jump.isVisible())
        w.jump.click()
        self.assertEqual(w.editor.textCursor().selectedText(), "print x")
        first_error = w.output.toPlainText()
        w.execute()
        self.assertEqual(w.output.toPlainText(), first_error)
        w.editor.setPlainText("print 8")
        self.assertTrue(w.jump.isHidden())
        w.escape()
        w.open_editor.click()
        self.assertEqual(w.editor.toPlainText(), "print 8")

    def draft(self):
        self.w.switch(True)
        self.w.editor.selectAll()
        self.w.editor.insertPlainText('print "Привет"')
        self.addCleanup(self.w.editor.document().setModified, False)
        return Path(self.preferences.fileName()).with_name("Задача.nlang")

    def test_round_trip(self):
        w = self.w
        path = self.draft()
        self.assertIn("*", w.file_button.text())
        with patch("nesty.window.QFileDialog.getSaveFileName", return_value=(str(path), "")):
            QTest.keyClick(w.editor, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(path.read_text(encoding="utf-8"), 'print "Привет"')
        self.assertFalse(w.editor.document().isModified())
        w.new_file()
        self.assertEqual(w.editor.toPlainText(), "")
        with patch("nesty.window.QFileDialog.getOpenFileName", return_value=(str(path), "")):
            w.open_file()
        w.execute()
        self.assertEqual(w.output.toPlainText(), "Привет")
        w.editor.insertPlainText("#")
        self.assertFalse(w.output.toPlainText())

    def test_cancel_close(self):
        self.draft()
        QTimer.singleShot(0, lambda: self.app.activeModalWidget().reject())
        self.assertFalse(self.w.close())
        self.assertTrue(self.w.editor.document().isModified())

    def test_cancel_save_on_new(self):
        self.draft()
        with patch("nesty.window.QFileDialog.getSaveFileName", return_value=("", "")):
            QTimer.singleShot(0, lambda: self.app.activeModalWidget().defaultButton().click())
            self.w.new_file()
        self.assertEqual(self.w.editor.toPlainText(), 'print "Привет"')
        self.assertTrue(self.w.editor.document().isModified())

    def test_failed_write(self):
        path = self.draft() / "missing.nlang"
        with patch("nesty.window.QFileDialog.getSaveFileName", return_value=(str(path), "")), \
                patch.object(QMessageBox, "warning") as warn:
            self.assertFalse(self.w.save_file())
            warn.assert_called_once()
        self.assertIsNone(self.w.path)
        self.assertTrue(self.w.editor.document().isModified())

    def test_bad_input(self):
        path = self.draft()
        with patch("nesty.window.QFileDialog.getOpenFileName", return_value=(str(path), "")), \
                patch.object(QMessageBox, "warning") as warn:
            self.w.editor.document().setModified(False)
            for raw in (b"\xff", b"a"*50001, b"\0"):
                path.write_bytes(raw)
                self.w.open_file()
                self.assertEqual(self.w.editor.toPlainText(), 'print "Привет"')
            self.assertEqual(warn.call_count, 3)

    def test_line_reading(self):
        self.draft()
        self.w.editor.insertPlainText("\n")
        with patch.object(self.w, "say") as say:
            QTest.keyClick(self.w.editor, Qt.Key.Key_F6)
            say.assert_called_once_with("Строка 2. Пустая строка")
