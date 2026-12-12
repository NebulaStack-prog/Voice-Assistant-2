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
            result[f"прибавь {number} к {word}"] = f"add {n} to {name}"
            result[f"вычти {number} из переменной {word}"] = f"subtract {n} from {name}"
            result[f"умножь переменную {word} на {number}"] = f"multiply {name} by {n}"
    for n, number in enumerate(NUMBERS):
        times = "раза" if 2 <= n <= 4 else "раз"
        result[f"повтори {number} {times}"] = f"repeat {n} times"
    return result


LINES = vocabulary()
