import unittest
from nesty.academy.courses import validate, tasks


class TestImport(unittest.TestCase):
    def test_roundtrip(self):
        record = validate(dict(language="NLang", question="Плюс один", cases=[[0,1],[1,2]]))
        record["lessons"][0]["hints"] = ["Сложение", "Прибавьте один"]
        record["lessons"] *= 2
        a, b = tasks(validate(record))
        self.assertNotEqual(a.key, b.key)
        self.assertTrue(a.assess("print x + 1")[0])
        self.assertEqual(len(b.hints), 2)
        record["lessons"][0]["hints"] *= 3
        with self.assertRaises(ValueError):
            validate(record)

    def test_unknown(self):
        for obj in [[], {"title": "Курс", "lessons": None}, {"language": "Python", "code": "0"}]:
            with self.assertRaises(ValueError):
                validate(obj)
