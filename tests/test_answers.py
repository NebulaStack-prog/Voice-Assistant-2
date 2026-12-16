import unittest

from nesty.academy.answers import judge
from nesty.core.intelligence import Gateway, Request, Operation
from nesty.academy.curriculum import BY_KEY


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

    def test_long_yes_no(self):
        self.assertTrue(BY_KEY["privacy-1"].assess("Нет, не стоит повторять пароль.")[0])
        self.assertTrue(BY_KEY["privacy-2"].assess("Да, копия поможет восстановить данные.")[0])
        self.assertFalse(BY_KEY["privacy-1"].assess("нет, можно")[0])
        self.assertFalse(BY_KEY["io-0"].assess("Ввод – неправильный ответ.")[0])

    def test_conflicting_terms_and_units(self):
        from nesty.academy.curriculum import INDEX
        self.assertTrue(INDEX["bits-1"].assess("Двадцать четыре бита.")[0])
        ok, why = INDEX["bits-1"].assess("24 байта")
        self.assertFalse(ok)
        self.assertIn("единицу измерения", why)
        for key, text in [("memory-2", "на диске и в памяти"), ("more-web-3", "L и W"),
                          ("search-1", "да, сортировка необязательна"),
                          ("more-binarysearch-0", "в неупорядоченном и отсортированном"),
                          ("more-folders-1", "папка и файл")]:
            self.assertFalse(INDEX[key].assess(text)[0], text)
