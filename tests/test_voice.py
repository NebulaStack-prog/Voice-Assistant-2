import json
import os
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from nesty.window import Window
from nesty.audio.voice import COMMANDS, Listener, command, model_path


class VoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_cyrillic_profile_and_nested_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp) / "я" / "Voice-Assistant-2"
            root = project / "vosk-model-small-ru-0.22"
            with self.assertRaises(FileNotFoundError):
                model_path(root)
            for folder in (root / root.name, root):
                for item in ("am/final.mdl", "conf/model.conf"):
                    path = folder / item
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.touch()
                with patch.object(Path, "cwd", return_value=project):
                    result = model_path(root)
                    self.assertTrue(result.isascii())
                    self.assertEqual(project / result, folder)

    def test_exact_commands(self):
        for phrase, action in COMMANDS.items():
            data = dict(text=phrase, result=[{"conf": 0.9}])
            self.assertEqual(command(json.dumps(data)), action)
            data["result"].append({"conf": 0.1})
            self.assertIsNone(command(json.dumps(data)))
        self.assertIsNone(command('{"text":"[unk]", "result":[{"conf":1}]}'))
        self.assertIsNone(command('{}'))

    def test_missing_model(self):
        worker = Listener()
        with patch("nesty.audio.voice.model", side_effect=OSError):
            worker.run()
        self.assertIsNone(worker.action)
        self.assertIn("Модель", worker.message)

    def window(self):
        w = Window()
        self.addCleanup(w.close)
        w.show()
        w.activateWindow()
        self.app.processEvents()
        return w

    def test_navigation(self):
        w = self.window()
        with patch.object(w, "say") as say:
            w.voice_action("next")
            say.assert_called_with("Строка 2. set i to 1")
            w.voice_action("previous")
            say.assert_called_with("Строка 1. set s to 0")
        w.voice_action("run")
        self.assertEqual(w.output.toPlainText(), "55")

    def test_cancel_ignores_late_command(self):
        w = self.window()
        with patch.object(Listener, "start"):
            QTest.keyClick(w, Qt.Key.Key_F8)
            worker = w.listener
            QTest.keyClick(w, Qt.Key.Key_Escape)
            worker.action = "run"
            worker.finished.emit()
            self.assertIsNone(w.listener)
            self.assertEqual(w.output.toPlainText(), "")

    def test_worker_result(self):
        w = self.window()
        with patch.object(Listener, "start"):
            w.toggle_voice()
            w.listener.action = "run"
            w.listener.finished.emit()
            self.assertEqual(w.output.toPlainText(), "55")
