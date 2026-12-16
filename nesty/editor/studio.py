"""Code navigation, bounded replay and a translator for the teaching subset."""
import json
import keyword
import re
from collections import deque
from nesty.editor.engine import parse_program, spoken_code, trace


class Replay:
    """Keep 400 states. The trace output is append-only, so keep its length per step."""
    def __init__(self, source, python):
        self.events = trace(source, python)
        self.frames = deque(maxlen=400)
        self.index = -1
        self.end = False
        self.failure = None

    def move(self, offset):
        index = self.index + offset
        if index < 0:
            raise IndexError("Начало доступной истории")
        if index == len(self.frames):
            if self.failure:
                raise ValueError(self.failure)
            if self.end:
                raise StopIteration
            try:
                line, env, out, event = next(self.events)
            except StopIteration:
                self.end = True
                raise
            except ValueError as exc:
                self.failure = str(exc)
                raise
            previous = self.frames[-1][1] if self.frames else {}
            changes = [(k, previous.get(k), v) for k, v in env.items() if previous.get(k) != v]
            self.frames.append((line, env, out, len(out), event, changes))
            index = len(self.frames)-1
        self.index = index
        line, env, out, length, event, changes = self.frames[index]
        return line, env, out[:length], event, changes

    def history(self, name=None):
        rows = []
        for i in range(self.index + 1):
            line, _, _, _, _, changes = self.frames[i]
            rows.extend(f"Строка {line}. {change_text(*change)}" for change in changes if not name or change[0] == name)
        return "\n".join(rows) or "Изменений пока нет."


def change_text(name, before, after):
    return f"{name} получает {after}" if before is None else f"{name} было {before}, стало {after}"


def hint(message):
    lowered = message.lower()
    for fragment, tip in [
        ("деление на ноль", "Проверьте делитель на этом шаге. Перед делением можно проверить, что он не равен нулю."),
        ("не определена", "Найдите первое присваивание. Убедитесь, что оно выполнено до чтения переменной и регистр букв совпадает."),
        ("не найден end", "Закройте блок отдельной строкой. Вложенные блоки закрываются от внутреннего к внешнему."),
        ("лимит операций", "Возможен длинный или бесконечный цикл. Проверьте через F7, приближается ли счётчик к выходу из цикла."),
        ("indent", "Проверьте отступ после двоеточия. Для тела блока используйте четыре пробела."),
        ("отрицательное", "Число повторений должно быть не меньше нуля."),
        ("лимит вывода", "Проверьте, нужно ли печатать значение на каждой итерации."),
        ("вне учебного", "Разделите вычисление на простые присваивания. В print передайте одно имя, число или строку."),
        ("unknown", "Проверьте написание операции."),
        ("неизвестная команда", "Проверьте имя команды и парность if и end if, while и end while, repeat и end repeat."),
    ]:
        if fragment in lowered:
            return tip
    return "Проверьте знаки и границы блока. F4 переводит к строке ошибки, если её номер известен."


def describe(source, python, current):
    nodes = parse_program(source, python)
    rows, path, names = [], [], set()
    lines = source.splitlines()
    def visit(block, depth=0):
        for line, op, *args in block:
            body = []
            if op in ("if", "while"):
                body = args[1] + args[2]
            elif op in ("repeat", "for"):
                body = args[-1]
            if op in ("if", "while", "repeat", "for"):
                label = {"if": "условие", "while": "цикл пока", "repeat": "повтор", "for": "счётный цикл"}[op]
                rows.append(f"Строка {line}. Вложенность {depth}. {label}. {spoken_code(lines[line-1])}")
                if line <= current <= last(line, body):
                    path.append(f"{label} со строки {line}")
                visit(body, depth + 1)
            if op in ("for", "set", "binary", "divide", "multiply", "mod") and args[0]:
                names.add(args[0])
            elif op in ("add", "subtract"):
                names.add(args[1])

    def last(line, body):
        if not body:
            return line
        i, op, *args = body[-1]
        if op in ("if", "while"):
            return last(i, args[1] + args[2])
        if op in ("repeat", "for"):
            return last(i, args[-1])
        return i

    visit(nodes)
    return "\n".join([f"Строка {current} из {max(1, len(lines))}. " + (", ".join(path) or "Основной блок."),
                      "Переменные. " + (", ".join(sorted(names)) or "нет"),
                      f"Циклов и условий – {len(rows)}.", *rows])


def translate(source):
    nodes = parse_program(source)
    symbols = {"add": "+", "subtract": "-", "multiply": "*", "divide": "//", "mod": "%"}
    tests = dict(zip(("greater than", "less than", "equal to", "not equal to",
                      "at least", "at most", "="), (">", "<", "==", "!=", ">=", "<=", "==")))
    used = set(re.findall(r"\w+", source))
    lines = []

    def atom(value):
        if re.fullmatch(r"-?\d+", value):
            return str(int(value))
        if (keyword.iskeyword(value) or value in ("range", "print", "__debug__")
                or not value.isascii()):
            raise ValueError(f"Для перевода переименуйте переменную {value}.")
        return value

    def render(block, level):
        prefix = "    " * level
        for line, op, *args in block:
            def emit(text):
                lines.append(prefix + text)
            if op == "set":
                emit(f"{atom(args[0])} = {atom(args[1])}")
            elif op == "text":
                emit("print(" + json.dumps(args[0], ensure_ascii=False) + ")")
            elif op == "print":
                emit(f"print({atom(args[0])})")
            elif op == "binary":
                target, left, kind, right = args
                expr = f"{atom(left)} {symbols[kind]} {atom(right)}"
                if not target:
                    tmp = f"_out{line}"
                    while tmp in used:
                        tmp += "_"
                    emit(f"{tmp} = {expr}")
                    emit(f"print({tmp})")
                else:
                    emit(f"{atom(target)} = {expr}")
            elif op in symbols:
                a, b = args[::-1] if op in ("add", "subtract") else args
                emit(f"{atom(a)} {symbols[op]}= {atom(b)}")
            else:
                if op == "repeat":
                    counter = f"_i{line}"
                    while counter in used:
                        counter += "_"
                    if args[0].startswith("-"):
                        raise ValueError(f"Строка {line}: отрицательное число повторений")
                    emit(f"for {counter} in range({atom(args[0])}):")
                else:
                    a, test, b = args[0]
                    emit(f"{op} {atom(a)} {tests.get(test, test)} {atom(b)}:")
                if not args[1]:
                    raise ValueError(f"Строка {line}: добавьте команду в пустой блок.")
                render(args[1], level+1)
                if op == "if" and args[2]:
                    emit("else:")
                    render(args[2], level+1)
    render(nodes, 0)
    result = "\n".join(lines)
    parse_program(result, True)
    return result


def python_phrase(line, previous):
    """Translate a reviewed single dictation command, retaining indentation."""
    indent = len(previous) - len(previous.lstrip())
    if previous.rstrip().endswith(":"):
        indent += 4
    if line.startswith("end ") or line == "else":
        if indent < 4:
            raise ValueError("Нет отступа для завершения блока")
        return " " * (indent - 4) + ("else:" if line == "else" else "")
    if line.startswith(("if ", "while ")):
        content = line + ":"
    elif line.startswith("repeat "):
        content = f"for i in range({line.split()[1]}):"
    else:
        content = translate(line)
    return " " * indent + content


def narrate_source(source):
    """Announce indentation changes and the delimiters needed for Python dictation."""
    parts = []
    previous = 0
    for i, line in enumerate(source.splitlines(), 1):
        if not line.strip():
            continue
        indent = len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip())
        label = f"Строка {i}. "
        if line.strip().startswith("end "):
            label += "Закрытие блока. "
        elif line.strip().endswith(":") or re.match(r"\s*(if|while|repeat) ", line):
            label += "Открытие блока. "
        if previous > indent and not line.strip().startswith("end "):
            label += "Выход из блока. "
        if indent != previous:
            label += (f"Отступ {indent}. " if indent else "Без отступа. ")
        previous = indent
        text = spoken_code(line).replace("(", " открыть скобку ").replace(")", " закрыть скобку ")
        text = text.replace(":", " двоеточие ").replace('"', " кавычки ").replace("#", " комментарий ")
        parts.append(label + text.strip())
    return ".\n".join(parts)
