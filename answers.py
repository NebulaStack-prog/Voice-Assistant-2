"""Conservative Russian short-answer checking. Never used for source code or typing."""
import re
from difflib import SequenceMatcher
from dataclasses import dataclass

import dictation


@dataclass(frozen=True)
class Verdict:
    correct: bool
    message: str = ""
    clarify: bool = False


UNCLEAR = Verdict(False, "Уточните один ответ без отрицаний и альтернатив.", True)
NEGATIVE = set("не нет ни нельзя неверно наоборот никогда ошибочно неверный неправильно кроме исключая без против ошибочный неправда".split())
MAYBE = set("или либо наверное возможно сомневаюсь кажется разве может".split())
FORMS = {
    "ввод": "ввод ввода вводу вводом вводе вводит вводить вход входа",
    "вывод": "вывод вывода выводу выводом выводе выводит выводить выход выхода",
    "процессор": "процессор процессором процессора процессоре процессору процессоры цпу cpu",
    "диск": "диск диска диске диском накопитель накопителе накопителя накопителем ssd hdd",
    "дисплей": "дисплей дисплея дисплеем дисплее брайлевский брайлевском",
    "цикл": "цикл цикла циклом циклы повторение повторением циклический",
    "ветвление": "ветвление ветвлением ветвления условие условием развилка",
    "клиент": "клиент клиентом клиента браузер браузером",
    "сервер": "сервер сервером сервера серверу сервере",
    "вправо": "право вправо направо справа правую",
    "влево": "лево влево налево слева левую",
    "заголовок": "заголовок заголовки заголовка заголовком заголовкам",
    "субтитры": "субтитры субтитров субтитрами субтитрах",
    "tab": "tab таб табуляция табуляции табом",
    "shift": "shift шифт шифтом",
    "пробел": "пробел пробелом пробела space",
    "да": "да верно конечно ага",
    "нет": "нет нельзя неверно",
    "стек": "стек стека стеком стеке",
    "очередь": "очередь очереди очередью",
    "папка": "папка папку папки папке каталог каталоге директория",
    "файл": "файл файла файле файлом",
    "рекурсия": "рекурсия рекурсии рекурсией",
    "список": "список списка списке списком",
    "словарь": "словарь словаря словаре словарем",
}
ROOT = {w: name for name, forms in FORMS.items() for w in forms.split()}
OTHER = {"ввод": {"вывод"}, "вывод": {"ввод"}, "процессор": {"диск"}, "диск": {"память", "оперативную", "озу"},
         "клиент": {"сервер"}, "сервер": {"клиент"}, "цикл": {"ветвление"}, "ветвление": {"цикл"},
         "вправо": {"влево"}, "дисплей": {"микрофон"}, "заголовок": {"цвет"}, "субтитры": {"фон"},
         "стек": {"очередь"}, "очередь": {"стек"}, "словарь": {"список"}, "список": {"словарь"}}
NUM = {k: int(v) for k, v in dictation.VALUES.items() if v.isdigit()}
NUM.update(dict(zip("нуля одного двух трех четырех пяти шести семи восьми девяти десяти".split(), range(11))))
NUM.update(dict(zip("сто двести триста четыреста пятьсот шестьсот семьсот восемьсот девятьсот".split(), range(100, 1000, 100))))
NUM.update({"нуль": 0, "двум": 2, "одним": 1})
THOUSAND = {"тысяч", "тысяча", "тысячи"}
FILL = set("ну э значит ответ я считаю думаю что это будет равно равен получается получится результат всего мой точно равно числу здесь число программа выведет составляет должно быть равна так вот".split())
UNITS = set("байт байта байтов бит бита битов пикселей пикселя отсчетов раз раза значений значения папки папок вариантов сравнений сравнений ячеек секунд шагов".split())


def words(text):
    return re.findall(r"[\w]+|[-+*/%<>=]", text.casefold().replace("ё", "е").replace("−", "-"))


def number(parts):
    if not parts:
        return None
    negative = parts[0] in ("-", "минус")
    if negative or parts[0] in ("+", "плюс"):
        parts = parts[1:]
    if not parts:
        return None
    if len(parts) == 1 and parts[0].isdecimal():
        return ("-" if negative else "") + parts[0]
    if len(parts) > 1 and all(NUM.get(w) in (0, 1) for w in parts):
        return "".join(str(NUM[w]) for w in parts) if not negative else None
    total = group = 0
    limit = 1000
    for i, w in enumerate(parts):
        if w in THOUSAND and not total and (i == 0 or group):
            total, group, limit = (group or 1) * 1000, 0, 1000
            continue
        n = NUM.get(w)
        if n is None or n >= limit or (n == 0 and len(parts) > 1):
            return None
        group += n
        limit = 100 if n >= 100 else 10 if n >= 20 else 0
    return str((-1 if negative else 1) * (total + group))


def judge(text, solution, tip=""):
    choices = solution.split("|")
    if len(text) > 800:
        return UNCLEAR
    tokens = words(text)
    if not tokens:
        return UNCLEAR
    if any(w in MAYBE for w in tokens) or "?" in text:
        return UNCLEAR
    target = words(choices[0])
    mismatch = Verdict(False, "Ответ не соответствует условию. " + tip)
    if target in (["да"], ["нет"]):
        simple = [w for w in tokens if w not in FILL]
        if simple and all(ROOT.get(w) == target[0] for w in simple):
            return Verdict(True)
        if len(simple) == 1 and ROOT.get(simple[0]) in ("да", "нет"):
            return mismatch
        return UNCLEAR
    if NEGATIVE.intersection(tokens) or set(tokens) & {"ошибка", "ложь", "отрицаю"}:
        return UNCLEAR
    if re.fullmatch(r"-?\d+", choices[0]):
        value = number([w for w in tokens if w not in FILL | UNITS])
        if value is None:
            return UNCLEAR
        if value != choices[0]:
            return Verdict(False, f"Получено число {value}. Проверьте вычисление. " + tip)
        return Verdict(True)
    if any(tokens == words(c) for c in choices):
        return Verdict(True)
    concepts = {ROOT.get(w, w) for w in tokens}
    roots = {ROOT.get(w, w) for c in choices for w in words(c) if w not in {"на", "брайля"}}
    conflict = any(OTHER.get(root, set()) & concepts for root in roots)
    if concepts & roots:
        if conflict or any(w in tokens for w in ("а", "но", "ошибочно")):
            return UNCLEAR
        if any(len(words(c)) == 1 and ROOT.get(words(c)[0], words(c)[0]) in concepts for c in choices):
            return Verdict(True)
    if conflict:
        return mismatch
    simple = [w for w in tokens if w not in FILL]
    if len(simple) == 1 and len(simple[0]) >= 5 and simple[0] not in ROOT:
        for correct in roots:
            if len(correct) >= 6 and simple[0][0] == correct[0] and SequenceMatcher(
                    None, simple[0], correct).ratio() >= .85:
                return Verdict(True)
    return mismatch
