"""Small offline nearest-neighbour intent model, trained from labelled Russian examples."""
import re
from collections import Counter
from functools import lru_cache
from math import log, sqrt

EXAMPLES = {
    "editor": "открой редактор|включи редактор|перейди в редактор|покажи редактор кода|открыть редактор|хочу писать код|переключись на редактор",
    "home": "на главную|вернись на главный экран|домой|верни меня к роботу|закрой редактор|вернуться на главную",
    "step": "следующий шаг|сделай один шаг|выполни одну строку|шаг отладки|шаг вперёд",
    "reset": "останови отладку|сбрось отладку|остановить отладку|заверши отладку",
    "run": "запусти программу|запустить код|выполни этот код|выполни программу|запуск программы|запусти мой код|выполнить код|запускай программу",
    "new": "новая программа|создай новую программу|новый файл|создать новый файл",
    "code": "прочитай код|прочитай программу|прочитай мой код|прочти весь код|озвучь код|прочитай весь текст программы|читать код|зачитай программу",
    "line": "прочитай строку|озвучь текущую строку|что в этой строке|прочти эту строчку|номер строки",
    "next": "прочитай следующую строку|следующая строка|на строчку ниже|перейди к следующей строке|вниз на строку|строка вниз",
    "previous": "прочитай предыдущую строку|предыдущая строка|на строчку выше|перейди к предыдущей строке|вверх на строку|строка вверх",
    "result": "прочитай результат|озвучь вывод|что получилось|прочти результат программы|скажи ответ|прочитай вывод программы",
    "error": "перейди к ошибке|покажи ошибку|где ошибка|найди строку с ошибкой|перейти к ошибке",
}

FILLER = {"пожалуйста", "давай", "можешь", "мне", "сейчас", "пожалуй", "ну",
          "теперь", "ты", "быстро"}


def clean(text):
    return " ".join(w for w in text.lower().replace("ё", "е").split() if w not in FILLER)


def features(text):
    counts = Counter()
    for word in text.split():
        padded = "^" + word + "$"
        counts.update(padded[i:i+3] for i in range(len(padded)-2))
        counts["=" + word] += 2
    return counts


class IntentModel:
    def __init__(self, examples):
        samples = [(label, features(clean(phrase))) for label, phrases in examples.items()
                   for phrase in phrases.split("|")]
        df = Counter(term for _, row in samples for term in row)
        self.idf = {k: 1 + log((1+len(samples))/(1+n)) for k, n in df.items()}
        self.samples = [(label, self.vector(row)) for label, row in samples]

    def vector(self, counts):
        row = {k: v * self.idf.get(k, 4) for k, v in counts.items()}
        length = sqrt(sum(v*v for v in row.values())) or 1
        return {k: v/length for k, v in row.items()}

    def predict(self, text):
        query = self.vector(features(text))
        scores = Counter()
        for label, row in self.samples:
            score = sum(v * query.get(k, 0) for k, v in row.items())
            scores[label] = max(score, scores[label])
        (label, first), (_, second) = scores.most_common(2)
        if first >= 0.53 and first - second >= 0.075:
            return label
        return None


@lru_cache(maxsize=1)
def classifier():
    return IntentModel(EXAMPLES)


def intent(text):
    text = clean(text)
    if re.search(r'\b(не|нет|отмена|нельзя|и|или|без|никогда)\b', text):
        return None
    if len(text.split()) < 2 and text != "домой":
        return None
    label = classifier().predict(text)
    if label == "editor" and not re.search(r"редактор|писать код", text):
        return None
    # Actions that modify state require explicit language.
    if label == "run" and not (re.search(r"\b(запус|выполн)", text) and re.search(r"\b(код|программ)", text)):
        return None
    if label == "new" and not re.search(r'\bнов', text):
        return None
    if label == "reset" and "отлад" not in text:
        return None
    return label


def voice_examples():
    return [s for group in EXAMPLES.values() for s in group.split("|")] + [
        "не запускай программу", "не надо", "нет", "отмена", "нельзя", "и", "или", "без", "никогда", *sorted(FILLER)]


# Numeric values and variable names are kept out of the model's decisions.
CODE_EXAMPLES = {
    "set": "сделай VAR равным NUM|пусть VAR станет NUM|установи для VAR значение NUM|запиши NUM в VAR|задай VAR NUM",
    "+=": "увеличь VAR на NUM|увеличить значение VAR на NUM|прибавь к VAR NUM|добавь к VAR число NUM|к VAR прибавь NUM",
    "-=": "уменьши VAR на NUM|уменьшить значение VAR на NUM|отними от VAR NUM|из VAR вычти NUM",
    "*=": "умножь значение VAR на NUM|умножить VAR на NUM",
    "/=": "раздели значение VAR на NUM|разделить VAR на NUM",
    "print": "покажи мне VAR|скажи чему равен VAR|выведи значение VAR на экран|выведи на экран VAR",
}


@lru_cache(maxsize=1)
def code_classifier():
    return IntentModel(CODE_EXAMPLES)


def code_intent(parts):
    variables = [w for w in parts if w in ("x", "y", "z", "s")]
    numbers = [w for w in parts if w.isdecimal()]
    if len(variables) != 1 or len(numbers) > 1:
        return None
    masked = clean(" ".join("VAR" if w in variables else "NUM" if w in numbers else w for w in parts))
    verbs = {"set": ("сделай", "станет", "установи", "запиши", "задай"),
             "+=": ("увелич", "прибав", "добав"), "-=": ("уменьш", "отним", "вычти"),
             "*=": ("умнож",), "/=": ("раздел",), "print": ("покаж", "скаж", "вывед")}
    candidates = [k for k, roots in verbs.items() if any(w.startswith(roots) for w in parts)]
    if len(candidates) != 1 or any(w in parts for w in ("не", "нет", "и", "или", "минус", "плюс", "отмена")):
        return None
    label = code_classifier().predict(masked)
    if label != candidates[0]:
        return None
    if label == "print":
        return f"print {variables[0]}" if not numbers else None
    if numbers:
        if label == "set":
            return f"set {variables[0]} to {numbers[0]}"
        return f"{variables[0]} {label} {numbers[0]}"
    return None
