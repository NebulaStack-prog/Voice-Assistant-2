import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from nesty.editor.engine import run, trace
from nesty.window import Window
from nesty.ui.reading import Panel, read_document
from nesty.audio.dictation import LINES


class StudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def window(self):
        w = Window(QSettings(str(self.root / "prefs.ini"), QSettings.Format.IniFormat))
        self.addCleanup(w.close)
        self.addCleanup(w.editor.document().setModified, False)
        w.show()
        w.activateWindow()
        self.app.processEvents()
        return w

    def test_python(self):
        source = "x = 2\nwhile x < 5:\n    x += 1\nif x == 5:\n    y = x * 3\n    print(y)"
        self.assertEqual(run(source, True), "15")
        self.assertEqual(run('print("Привет")', True), "Привет")

    def test_unsupported_python(self):
        for source in ("import os", "print(open('x'))", "while 1 == 1:\n    print(1)",
                       "x = 1 // 0", "y = x", "print(2 ** 10000)", "x = 2\nif x"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                run(source, True)

    def test_trace(self):
        steps = list(trace("set s to 1\nrepeat 2 times\nadd 3 to s\nend repeat\nprint s"))
        self.assertEqual([s[0] for s in steps], [1, 2, 3, 2, 3, 5])
        self.assertEqual([s[1]["s"] for s in steps], [1, 1, 4, 4, 7, 7])

    def test_nlang_editor(self):
        w = self.window()
        w.load_program(None, "set s to 0\nrepeat 9 times\ns += 5\nend repeat\nprint s")
        w.execute()
        self.assertEqual(w.output.toPlainText(), "45")
        w.step()
        self.assertIn("s = 0", w.output.toPlainText())
        w.editor.setPlainText("print undefined")
        self.assertIsNone(w.debugger)
        w.step()
        self.assertEqual(w.error_line, 1)
        w.new_file()
        self.assertEqual(w.editor.accessibleName(), "Редактор NLang")

    def test_voice_input(self):
        w = self.window()
        w.new_file()
        for phrase in ("создай переменную икс со значением пять", "прибавь один к икс", "выведи икс"):
            QTimer.singleShot(0, lambda: self.app.activeModalWidget().defaultButton().click())
            w.confirm_line(LINES[phrase])
        QTimer.singleShot(0, lambda: self.app.activeModalWidget().reject())
        w.confirm_line("print 0")
        w.execute()
        self.assertEqual(w.output.toPlainText(), "6")
        w.editor.undo()
        self.assertNotIn("print", w.editor.toPlainText())

    def test_shortcuts(self):
        w = self.window()
        QTest.keyClick(w, Qt.Key.Key_F7)
        self.assertIn("Строка 1", w.output.toPlainText())
        QTest.keyClick(w, Qt.Key.Key_F7, Qt.KeyboardModifier.ShiftModifier)
        self.assertIsNone(w.debugger)

    def test_document(self):
        path = self.root / "Книга.docx"
        with ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:r><w:t>Привет</w:t></w:r></w:p></w:document>')
        self.assertEqual(read_document(path), "Привет")
        path = path.with_suffix(".txt")
        path.write_text("текст", encoding="utf-8-sig")
        self.assertEqual(read_document(path), "текст")

    def test_empty_pdf(self):
        from pypdf import PdfWriter
        path = self.root / "test.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        writer.write(str(path))
        with self.assertRaisesRegex(ValueError, "слоя"):
            read_document(path)

    def test_captions(self):
        w = self.window()
        panel = Panel(w, True)
        self.assertIsNone(panel.worker)
        panel.receive("проба", False)
        self.assertEqual(panel.partial.text(), "проба")
        panel.receive("проба связи", True)
        self.assertEqual(panel.partial.text(), "")
        path = self.root / "captions.txt"
        with patch("nesty.ui.reading.QFileDialog.getSaveFileName", return_value=(str(path), "")):
            panel.save()
        self.assertEqual(path.read_text(encoding="utf-8"), "проба связи")
        panel.reject()

    def test_accessibility(self):
        w = self.window()
        w.large.setChecked(True)
        w.contrast.setChecked(True)
        self.assertIn("21px", w.editor.styleSheet())
        self.assertIn("black", w.output.styleSheet())
