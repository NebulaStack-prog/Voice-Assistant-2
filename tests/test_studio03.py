import unittest
import os
import tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import QSettings
from unittest.mock import patch
from nesty.window import Window
from nesty.editor.studio import Replay, translate
from nesty.editor.engine import run


class Work(unittest.TestCase):
    def test_debug(self):
        r = Replay("x=0\nwhile x < 5\nx+=2\nend while", False)
        rows = [r.move(1) for _ in range(8)]
        self.assertIn("Итерация 3", rows[6][3])
        self.assertIn("ложно", rows[-1][3])
        self.assertIn("6 < 5", rows[-1][3])
        self.assertIn("стало 6", r.history("x"))
        self.assertEqual(run(translate("x=4\nprint x + 3"), True), "7")
        r = Replay("x=1\nwhile x > 0\nx+=1\nend while", False)
        self.assertIn("цикл", [r.move(1) for _ in range(8)][-1][3])

    def test_switch(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as d:
            ini = QSettings(d+"/пример.ini", QSettings.Format.IniFormat)
            w = Window(ini)
            w.new_file()
            w.editor.insertPlainText("x=1\nprint x")
            w.line_action("up")
            w.add_page()
            w.editor.insertPlainText("print 7")
            w.activate_page(0)
            w.editor.undo()
            self.assertEqual(w.editor.toPlainText(), "x=1\nprint x")
            w.save_draft()
            restored = Window(ini)
            with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
                restored.restore_draft()
            self.assertEqual(len(restored.pages), 2)
            self.assertEqual(restored.editor.toPlainText(), "print 7")
            for win in (w, restored):
                for page in win.pages:
                    page.document.setModified(False)
                win.close()

    def test_restore_edit_does_not_replace_active_document(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as d:
            w = Window(QSettings(d+"/история.ini", QSettings.Format.IniFormat))
            w.new_file()
            w.editor.insertPlainText("x=3")
            w.editor.insertPlainText("\nprint x")
            with patch("nesty.editor.workspace.QInputDialog.getItem", side_effect=lambda *a: (a[3][1], True)):
                w.edit_history()
            self.assertEqual(len(w.pages), 2)
            self.assertEqual(w.editor.toPlainText(), "x=3")
            w.activate_page(0)
            self.assertEqual(w.editor.toPlainText(), "x=3\nprint x")
            for page in w.pages:
                page.document.setModified(False)
            w.close()
