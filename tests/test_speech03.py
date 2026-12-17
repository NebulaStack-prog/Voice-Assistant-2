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
