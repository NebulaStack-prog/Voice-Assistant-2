import json
import unittest
from voice import command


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
