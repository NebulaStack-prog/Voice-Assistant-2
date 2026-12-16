import unittest
from nesty.audio.speech import pronounce, model_config


class SpeechTests(unittest.TestCase):
    def test_terms(self):
        self.assertIn("пайтон", pronounce("Python"))
        self.assertEqual(pronounce("x увеличить на 1", True), "икс плюс равно 1")
        self.assertEqual(pronounce("printer"), "printer")
        self.assertIsNone(model_config("no-model.onnx"))
