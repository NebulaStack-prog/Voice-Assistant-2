import json
import unittest
from nesty.audio.voice import command


def heard(text, mode="command"):
    return command(json.dumps({"text": text, "result": [{"conf": .95}]}), mode)


class NaturalCommands(unittest.TestCase):
    def test_editor(self):
        for phrase in ("открой редактор", "перейди в редактор", "давай напишем программу",
                       "хочу программировать", "ну открой мне среду разработки пожалуйста"):
            self.assertEqual(heard(phrase), "editor")
        self.assertEqual(heard("открой редактор и затем прочитай строку"), "editor;line")
        self.assertEqual(heard("замени строку двадцать три"), "replace:23")
        self.assertEqual(heard("найди переменную икс"), "find:x")
        self.assertEqual(heard("открой редактор или курс"), "clarify")
        self.assertIsNone(heard("не открывай редактор"))
        self.assertIsNone(heard("запусти программу", "wake"))
        self.assertEqual(heard("нести", "wake"), "awake")

    def test_create(self):
        self.assertEqual(heard("создай переменную икс со значением пять"), "create:set x to 5")

    def test_wake_requires_a_single_word_in_open_vocabulary(self):
        from unittest.mock import patch
        from nesty.audio.voice import decoder, Listener
        with patch("nesty.audio.voice.model") as engine, patch("vosk.KaldiRecognizer") as recognizer:
            decoder(16000, "wake")
            recognizer.assert_called_once_with(engine.return_value, 16000)
            recognizer.return_value.SetWords.assert_called_once_with(True)
        worker = Listener()
        worker.mode = "wake"
        for text in ("насти", "запусти программу", "вместе", "нести книгу", "не надо"):
            worker.interpret(json.dumps({"text": text, "result": [{"conf": 1.0}]}))
            self.assertIsNone(worker.action)
            self.assertEqual(worker.heard, "")
        self.assertIsNone(command(json.dumps({"text":"нести", "result":[{"conf":.88}]}), "wake"))

    def test_move_with_words_in_vosk_dictionary(self):
        self.assertEqual(heard("переместить строку вверх"), "up")
        self.assertEqual(heard("перенеси строку вниз"), "down")
