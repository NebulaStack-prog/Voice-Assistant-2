import unittest

from answers import judge
from intelligence import Gateway, Request, Operation
from curriculum import BY_KEY


class Assessment(unittest.TestCase):
    def test_sentences(self):
        for phrase in ("Ввод!", "Микрофон служит для ввода данных.", "Для ввода, конечно.", "Это – ввод."):
            self.assertTrue(judge(phrase, "ввод|ввода").correct, phrase)
        for word, expected in [("двадцать четыре бита", "24"), ("минус два", "-2"),
                               ("две тысячи сорок восемь", "2048"), ("один один ноль", "110"),
                               ("процесор", "процессор"), ("на накопителе", "диск")]:
            self.assertTrue(judge(word, expected).correct, word)

    def test_negation(self):
        for phrase in ("не ввод", "вывод", "ввод или вывод", "ввод неверно", "это не ввод, а вывод"):
            self.assertFalse(judge(phrase, "ввод").correct)
        self.assertTrue(judge("ввод или вывод", "ввод").clarify)
        for phrase in ("не пять", "-5", "5.5", "5 или 4", "пятьдесят"):
            self.assertFalse(judge(phrase, "5").correct)
        self.assertFalse(judge("да, нельзя", "да").correct)
        self.assertFalse(BY_KEY["type-0"].assess("ФЫВА!")[0])

    def test_consent(self):
        class Remote:
            external = True
            def request(self, q, key):
                return q.text
        gateway = Gateway(Remote())
        req = Request(Operation.ANSWER, "test")
        with self.assertRaises(PermissionError):
            gateway.ask(req)
        gateway.enabled = True
        with self.assertRaises(PermissionError):
            gateway.ask(req)
        gateway.consent = lambda q: q == req
        self.assertEqual(gateway.ask(req), "test")
