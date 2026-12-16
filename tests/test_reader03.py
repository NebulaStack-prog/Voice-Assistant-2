import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
from pathlib import Path
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings
from nesty.window import Window
from nesty.ui.reading import Panel, read_document


class ReaderTests(unittest.TestCase):
    def test_positions(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as root:
            w = Window(QSettings(root+"/reader.ini", QSettings.Format.IniFormat))
            f = Path(root)/"Книга.md"
            f.write_text("# Раздел\nНачало\n# Часть\n| цена | 3 |", encoding="utf-8")
            text = read_document(f)
            self.assertIn("столбец 2. 3", text)
            p = Panel(w)
            p.pending_path = str(f)
            p.loaded(text)
            p.jump(1, "heading")
            self.assertEqual(p.text.textCursor().blockNumber(), 2)
            p.bookmark()
            p.reject()
            q = Panel(w)
            q.pending_path = str(f)
            q.loaded(text)
            self.assertEqual(q.text.textCursor().position(), q.marks[0])
            self.assertEqual(q.recent, [str(f)])
            q.clear_recent()
            self.assertFalse(w.preferences.contains("reader/recent"))
            q.reject()
            w.close()
