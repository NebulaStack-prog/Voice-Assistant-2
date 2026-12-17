import unittest
from nesty.audio.speech import pronounce, model_config


class SpeechTests(unittest.TestCase):
    def test_terms(self):
        self.assertIn("пайтон", pronounce("Python"))
        self.assertEqual(pronounce("x увеличить на 1", True), "икс плюс равно 1")
        self.assertEqual(pronounce("printer"), "printer")
        self.assertIsNone(model_config("no-model.onnx"))

    def test_piper_cyrillic_profile(self):
        import importlib.util
        import shutil
        import subprocess
        import sys
        import tempfile
        from pathlib import Path
        from nesty.audio.speech import _PIPER_SETUP

        if importlib.util.find_spec("piper") is None:
            self.skipTest("Optional Piper package is not installed")
        from piper.phonemize_espeak import ESPEAK_DATA_DIR

        # A bad path can terminate the interpreter inside eSpeak.
        probe = """
from pathlib import Path
import sys
import piper.phonemize_espeak as espeak
espeak.ESPEAK_DATA_DIR = Path(sys.argv[1])
""" + _PIPER_SETUP + """
assert not os.path.isabs(data_dir) and data_dir.isascii()
assert espeak.EspeakPhonemizer(data_dir).phonemize('ru', 'Привет, я Ирина')
"""
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp) / "я" / "NestyVoice" / "piper" / ESPEAK_DATA_DIR.name
            shutil.copytree(ESPEAK_DATA_DIR, data)
            args = [sys.executable, "-X", "utf8", "-c", probe, str(data)]
            subprocess.run(args, timeout=30, check=True)
            (data / "phontab").unlink()
            self.assertEqual(subprocess.run(args, timeout=30).returncode, 42)

    def test_select_denis_alongside_existing_irina(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        from nesty.audio.voices_ui import VoiceSettings
        from nesty.window import Window

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            python = root / "python.exe"
            python.touch()

            def files(key="irina"):
                return python, root / (key + ".onnx")

            def install(key):
                model = files(key)[1]
                model.touch()
                Path(str(model) + ".json").write_text('{"audio":{"sample_rate":22050}}')

            ini = str(root / "test.ini")
            settings = QSettings(ini, QSettings.Format.IniFormat)
            settings.setValue("irina", True)
            install("irina")
            with patch("nesty.audio.speech.package_files", files):
                window = Window(settings)
                dialog = VoiceSettings(window)
                self.assertEqual(dialog.combo.currentData(), "@irina")
                self.assertEqual(dialog.combo.findData("@denis"), -1)
                install("denis")
                dialog.reload()
                self.assertEqual(dialog.combo.currentData(), "@irina")
                dialog.combo.setCurrentIndex(dialog.combo.findData("@denis"))
                dialog.select(dialog.combo.currentIndex())
                self.assertTrue(window.voice_actions["denis"].isChecked())
                self.assertFalse(window.voice_actions["irina"].isChecked())
                with patch("nesty.audio.speech.Narrator.start"):
                    window.speech.say("Привет")
                    self.assertEqual(window.speech.active.model, files("denis")[1])
                dialog.close()
                window.close()
                settings.sync()
                other = Window(QSettings(ini, QSettings.Format.IniFormat))
                self.assertEqual(other.speech.selected_voice(), "denis")
                other.silent.setChecked(True)
                other.voice_actions["irina"].trigger()
                self.assertEqual(other.speech.selected_voice(), "irina")
                other.voice_actions["irina"].trigger()
                self.assertFalse(other.speech.neural())
                other.close()
