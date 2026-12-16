import re
import random
import json
import operator
from nesty.editor.classroom import python_nodes

NAME = r'[a-zA-Z_]\w*'
VALUE = rf'(?:-?[0-9]{{1,9}}|{NAME})'
COMPARE = {'greater than': operator.gt, 'less than': operator.lt,
           'equal to': operator.eq, 'not equal to': operator.ne,
           'at least': operator.ge, 'at most': operator.le}
COMPARE.update({'>': operator.gt, '<': operator.lt, '>=': operator.ge,
                '<=': operator.le, '==': operator.eq, '!=': operator.ne, '=': operator.eq})
COND = rf'({VALUE})\s*([<>!=]=|[<>=]|\b(?:greater than|less than|not equal to|equal to|at least|at most)\b)\s*({VALUE})'
SYMBOLS = {'+': 'add', '-': 'subtract', '*': 'multiply', '/': 'divide', '//': 'divide', '%': 'mod'}
ARITH = r'(//|[-+*/%])'
EXPR = rf'({VALUE})\s*{ARITH}\s*({VALUE})'
CALCULATE = {'add': operator.add, 'subtract': operator.sub, 'multiply': operator.mul,
             'divide': operator.floordiv, 'mod': operator.mod}
RULES = [
    (rf'({NAME})\s*=\s*({VALUE})', 'set'),
    (rf'set ({NAME}) to ({VALUE})', 'set'),
    (rf'add ({VALUE}) to ({NAME})', 'add'),
    (rf'subtract ({VALUE}) from ({NAME})', 'subtract'),
    (rf'multiply ({NAME}) by ({VALUE})', 'multiply'),
    (rf'divide ({NAME}) by ({VALUE})', 'divide'),
    (rf'mod ({NAME}) by ({VALUE})', 'mod'),
    (rf'print ({VALUE})', 'print'),
    (r'print ("(?:[^"\\]|\\.)*")', 'text'),
]

SPOKEN = {
    ">=": "больше или равно", "<=": "меньше или равно", "==": "равно", "!=": "не равно",
    ">": "больше", "<": "меньше", "=": "равно", "+": "плюс", "-": "минус",
    "*": "умножить на", "/": "разделить на", "//": "целочисленно разделить на", "%": "остаток от деления на",
    "+=": "увеличить на", "-=": "уменьшить на", "*=": "умножить на",
    "/=": "разделить на", "//=": "целочисленно разделить на", "%=": "взять остаток от деления на",
}
SIGN = re.compile("|".join(map(re.escape, sorted(SPOKEN, key=len, reverse=True))))


def spoken_code(text):
    return re.sub(r"[ \t]+", " ", SIGN.sub(lambda m: " " + SPOKEN[m[0]] + " ", text)).strip()


def parse_program(source, python=False):
    if len(source) > 50000:
        raise ValueError('Превышен размер программы')
    lines = [(i, s.strip()) for i, s in enumerate(source.splitlines(), 1)
             if s.strip() and not s.strip().startswith('#')]
    if len(lines) > 200:
        raise ValueError('Максимум 200 строк')

    def parse(pos=0, stops=(), start=1):
        nodes = []
        while pos < len(lines):
            i, s = lines[pos]
            pos += 1
            if s in stops:
                return nodes, pos, s
            m = re.fullmatch(rf'repeat ({VALUE}) times', s)
            if m:
                body, pos, _ = parse(pos, ('end repeat',), i)
                nodes.append((i, 'repeat', m[1], body))
                continue
            m = re.fullmatch(rf'(if|while) {COND}', s)
            if m:
                kind, *cond = m.groups()
                body, pos, end = parse(pos, ('else', 'end if') if kind == 'if' else ('end while',), i)
                other = []
                if end == 'else':
                    other, pos, _ = parse(pos, ('end if',), i)
                nodes.append((i, kind, cond, body, other))
                continue
            # Standalone x + 1 and x += 1 both update x in NLang.
            m = re.fullmatch(rf'({NAME})\s*{ARITH}=?\s*({VALUE})', s)
            if m:
                target, symbol, right = m.groups()
                nodes.append((i, 'binary', target, target, SYMBOLS[symbol], right))
                continue
            m = re.fullmatch(rf'(?:set\s+({NAME})\s+to\s+|({NAME})\s*=\s*|print\s+){EXPR}', s)
            if m:
                target, alias, left, symbol, right = m.groups()
                nodes.append((i, 'binary', target or alias, left, SYMBOLS[symbol], right))
                continue
            for pattern, op in RULES:
                m = re.fullmatch(pattern, s)
                if m:
                    args = m.groups()
                    if op == 'text':
                        try:
                            args = (json.loads(args[0]).encode('utf-8').decode('utf-8'),)
                        except ValueError:
                            raise ValueError(f'Строка {i}: неверная строка') from None
                    nodes.append((i, op, *args))
                    break
            else:
                raise ValueError(f'Строка {i}: неизвестная команда или конец блока')
        if stops:
            raise ValueError(f'Строка {start}: не найден {stops[-1]}')
        return nodes, pos, None

    return python_nodes(source) if python else parse()[0]


def trace(source, python=False, explain=True):
    nodes = parse_program(source, python)
    env, output = {}, []
    steps = 0
    output_size = 0

    def tick(i):
        nonlocal steps
        steps += 1
        if steps > 10000:
            raise ValueError(f'Строка {i}: превышен лимит операций')

    def value(s):
        if re.fullmatch(r'-?[0-9]+', s):
            return int(s)
        if s not in env:
            raise ValueError(f'Переменная {s} не определена')
        return env[s]

    def store(name, number):
        if abs(number) > 10**100:
            raise ValueError('Число слишком велико')
        env[name] = number

    def emit(s):
        nonlocal output_size
        output_size += len(s) + 1
        if output_size > 100000:
            raise ValueError('Превышен лимит вывода')
        output.append(s)

    def condition(cond):
        a, op, b = cond
        return COMPARE[op](value(a), value(b))

    def comparison(cond):
        left, op, right = cond
        symbol = {v: k for k, v in COMPARE.items() if k != "="}[COMPARE[op]]
        result = condition(cond)
        return f"{value(left)} {symbol} {value(right)}. Условие " + ("истинно" if result else "ложно")

    def execute(nodes, context="", loop=None):
        for i, op, *args in nodes:
            tick(i)
            try:
                if op == 'set':
                    store(args[0], value(args[1]))
                elif op in ('add', 'subtract'):
                    a, b = args
                    store(b, value(b) + value(a) if op == 'add' else value(b) - value(a))
                elif op in ('multiply', 'divide', 'mod'):
                    a, b = args
                    x, y = value(a), value(b)
                    if op != 'multiply' and y == 0:
                        raise ValueError('Деление на ноль')
                    store(a, x*y if op == 'multiply' else x//y if op == 'divide' else x%y)
                elif op == 'print':
                    emit(str(value(args[0])))
                elif op == 'text':
                    emit(args[0])
                elif op == 'binary':
                    target, left, kind, right = args
                    x, y = value(left), value(right)
                    if kind in ('divide', 'mod') and y == 0:
                        raise ValueError('Деление на ноль')
                    result = CALCULATE[kind](x, y)
                    if target is None:
                        if abs(result) > 10**100:
                            raise ValueError('Число слишком велико')
                        emit(str(result))
                    else:
                        store(target, result)
                elif op in ('repeat', 'for'):
                    count = value(args[-2])
                    if op == 'repeat' and count < 0:
                        raise ValueError('Отрицательное число повторений')
                    if count <= 0:
                        yield i, env.copy(), output, 'Цикл пропущен'
                    for index in range(count):
                        tick(i)
                        if op == 'for':
                            store(args[0], index)
                        yield i, env.copy(), output, f'Повтор {index+1} из {count}'
                        yield from execute(args[-1], f'Итерация {index+1}. ')
                    continue
                elif op in ('if', 'while'):
                    iteration = 0
                    distance = None
                    diverging = 0
                    while True:
                        test = condition(args[0])
                        detail = comparison(args[0]) if explain else ""
                        if op == "while" and test:
                            iteration += 1
                            detail = f"Итерация {iteration}. " + detail
                            current = abs(value(args[0][0]) - value(args[0][2]))
                            diverging = diverging+1 if distance is not None and current >= distance else 0
                            distance = current
                            if diverging >= 3:
                                detail += ". Возможен бесконечный цикл. Проверьте изменение условия."
                        yield i, env.copy(), output, detail
                        if op == 'if':
                            yield from execute(args[1] if test else args[2], context, loop)
                            break
                        if not test:
                            break
                        tick(i)
                        yield from execute(args[1], f'Итерация {iteration}. ', args[0])
                    continue
                detail = ""
                if explain:
                    purpose = ("Вывод результата" if op in ("print", "text") or (op == "binary" and not args[0])
                               else "Присваивание" if op == "set" else "Вычисление и запись")
                    detail = context + purpose
                    if loop:
                        detail += ". После шага " + comparison(loop)
                        detail += ". Цикл продолжится" if condition(loop) else ". На проверке цикл завершится"
                yield i, env.copy(), output, detail
            except ValueError as e:
                if str(e).startswith('Строка '):
                    raise
                raise ValueError(f'Строка {i}: {e}') from None

    yield from execute(nodes)


def run(source, python=False):
    output = []
    for _, _, output, _ in trace(source, python, explain=False):
        pass
    return '\n'.join(output)


class Bandit:
    def __init__(self):
        self.q = [0.0]*3; self.n = [0]*3
    def choose(self):
        if random.random() < .1: return random.randrange(3)
        best = max(self.q)
        return random.choice([i for i in range(3) if self.q[i] == best])
    def update(self, a, r):
        self.n[a] += 1
        self.q[a] += (r-self.q[a])/self.n[a]
