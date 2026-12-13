import re

"""Finite voice vocabulary. Each phrase produces exactly one undoable line."""
NAMES = {"икс": "x", "игрек": "y", "зет": "z", "сумма": "s"}
NUMBERS = "ноль один два три четыре пять шесть семь восемь девять десять".split()


def vocabulary():
    result = {"конец цикла": "end repeat"}
    for word, name in NAMES.items():
        result[f"выведи {word}"] = f"print {name}"
        result[f"покажи значение переменной {word}"] = f"print {name}"
        for n, number in enumerate(NUMBERS):
            result[f"создай переменную {word} со значением {number}"] = f"set {name} to {n}"
            result[f"прибавь {number} к {word}"] = f"{name} += {n}"
            result[f"вычти {number} из переменной {word}"] = f"{name} -= {n}"
            result[f"умножь переменную {word} на {number}"] = f"{name} *= {n}"
    for n, number in enumerate(NUMBERS):
        times = "раза" if 2 <= n <= 4 else "раз"
        result[f"повтори {number} {times}"] = f"repeat {n} times"
    return result


LINES = vocabulary()

# Dictation is parsed after ASR. Exact old phrases remain valid.
TEENS = "десять одиннадцать двенадцать тринадцать четырнадцать пятнадцать шестнадцать семнадцать восемнадцать девятнадцать".split()
TENS = "двадцать тридцать сорок пятьдесят шестьдесят семьдесят восемьдесят девяносто".split()
VALUES = {**NAMES, "одну": "1", "одна": "1", "две": "2", "сто": "100"}
VALUES.update({w: str(i) for i, w in enumerate(NUMBERS[:10] + TEENS)})
VALUES.update({w: str(i*10) for i, w in enumerate(TENS, 2)})
OPERATORS = {"плюс": "+", "минус": "-", "умножить на": "*", "разделить на": "/",
             "поделить на": "/", "остаток от деления на": "%"}
COMPARISONS = {"больше": ">", "меньше": "<", "равен": "==", "равно": "==",
               "не равен": "!=", "не равно": "!=", "не меньше": ">=", "не больше": "<=",
               "больше или равно": ">=", "меньше или равно": "<=",
               "больше либо равно": ">=", "меньше либо равно": "<="}
ENDINGS = {"конец цикла": "end repeat", "закончи цикл": "end repeat",
           "конец повтора": "end repeat", "конец пока": "end while",
           "конец условия": "end if", "конец если": "end if", "иначе": "else"}
ACTIONS = {"прибавь": "+", "добавь": "+", "увеличь": "+", "увеличить": "+",
           "уменьши": "-", "уменьшить": "-", "вычти": "-", "умножь": "*",
           "раздели": "/", "подели": "/"}
ASSIGN = ("создай", "задай", "пусть", "установи", "присвоить", "запиши", "измени")
PRINT = ("выведи", "покажи", "распечатай", "вывести")
SKIP = ("переменная", "переменную", "переменной", "значение", "значением", "число", "числа", "со", "будет")


def dictation_examples():
    samples = [f"{var} {op} {number}" for var in NAMES
               for op in ("плюс", "минус", "равно") for number in NUMBERS]
    return [*samples, *LINES, *VALUES, *OPERATORS, *COMPARISONS, *ENDINGS, *ACTIONS, *ASSIGN, *PRINT,
            *SKIP, "если", "пока", "из", "до", "на", "повторить", "повтори", "раз", "раза",
            "пожалуйста", "давай", "теперь", "не надо", "нет", "отмена", "к", "минус пять",
            "пусть икс будет пять", "пусть икс будет равен десяти", "икс равно пять", "если икс меньше десяти",
            "пока икс больше нуля", "нуль", "нуля", "одного", "двух", "трёх", "четырёх",
            "пяти", "шести", "семи", "восьми", "девяти", "десяти"]


def tokens(text):
    words = [w for w in text.lower().replace("ё", "е").split()
             if w not in SKIP and w not in ("пожалуйста", "теперь", "давай")]
    genitive = "нуля одного двух трех четырех пяти шести семи восьми девяти десяти".split()
    parts = []
    for word in words:
        if parts and parts[-1] in TENS and word in NUMBERS[1:10]:
            word = str(int(VALUES[parts.pop()]) + int(VALUES[word]))
        parts.append(word)
    return [VALUES.get(w, str(genitive.index(w)) if w in genitive else "0" if w == "нуль" else w)
            for w in parts]


def parse_line(text):
    parts = tokens(text)
    if not parts:
        return None
    phrase = " ".join(parts)
    if phrase in ENDINGS:
        return ENDINGS[phrase]
    name = r"[xyzs]"
    value = r"(?:[xyzs]|-?[0-9]{1,9})"
    phrase = re.sub(r"(^|равно |равен |если |пока |больше |меньше |на |до |плюс |выведи )минус (\d+)", r"\1-\2", phrase)
    for words, sign in sorted({**COMPARISONS, **OPERATORS}.items(), key=lambda item: -len(item[0])):
        phrase = re.sub(rf"\b{words}\b", sign, phrase)
    m = re.fullmatch(rf"(если|пока) ({value}) (<=|>=|==|!=|<|>) ({value})", phrase)
    if m:
        return ("if" if m[1] == "если" else "while") + f" {m[2]} {m[3]} {m[4]}"
    m = re.fullmatch(rf"повтори(?:ть)? ({value})(?: раз| раза)?", phrase)
    if m:
        return f"repeat {m[1]} times"
    if parts[0] in PRINT:
        return "print " + parts[1] if len(parts) == 2 and re.fullmatch(value, parts[1]) else None
    if parts[0] in ACTIONS:
        m = re.fullmatch(rf"\w+ ({name}) на ({value})", phrase)
        if m and parts[0] != "вычти":
            return f"{m[1]} {ACTIONS[parts[0]]}= {m[2]}"
        m = re.fullmatch(rf"(прибавь|добавь|вычти) ({value}) (к|из) ({name})", phrase)
        if m and (m[1] == "вычти") == (m[3] == "из"):
            return f"{m[4]} {ACTIONS[m[1]]}= {m[2]}"
        return None
    if parts[0] in ASSIGN:
        phrase = phrase.partition(" ")[2]
    m = re.fullmatch(rf"({name}) (?:== |до |на )?({value})(?: ([-+*/%]) ({value}))?", phrase)
    if m:
        return f"set {m[1]} to {m[2]}" + (f" {m[3]} {m[4]}" if m[3] else "")
    m = re.fullmatch(rf"({name}) ([-+*/%]) ({value})", phrase)
    if m:
        return f"{m[1]} {m[2]}= {m[3]}"
    return None
