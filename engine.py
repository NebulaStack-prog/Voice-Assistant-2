import re
import random


def run(source):
    lines = [(i, s.strip()) for i, s in enumerate(source.splitlines(), 1) if s.strip()]
    def parse(pos=0, nested=False):
        nodes = []
        while pos < len(lines):
            i, s = lines[pos]; pos += 1
            if s == 'end repeat':
                if not nested: raise ValueError(f'Строка {i}: лишний конец цикла')
                return nodes, pos
            m = re.fullmatch(r'repeat (\d{1,4}) times', s)
            if m:
                body, pos = parse(pos, True)
                nodes.append((i, 'repeat', int(m[1]), body)); continue
            for pattern, op in [(r'set ([a-zA-Z_]\w*) to (-?\d{1,9}|[a-zA-Z_]\w*)', 'set'), (r'add (-?\d{1,9}|[a-zA-Z_]\w*) to ([a-zA-Z_]\w*)', 'add'), (r'print (-?\d{1,9}|[a-zA-Z_]\w*)', 'print')]:
                m = re.fullmatch(pattern, s)
                if m:
                    nodes.append((i, op, *m.groups())); break
            else: raise ValueError(f'Строка {i}: неизвестная команда')
        if nested: raise ValueError('Не найден end repeat')
        return nodes, pos
    if len(lines)>200: raise ValueError('Максимум 200 строк')
    nodes, _ = parse(); env = {}; output = []; steps = 0
    def value(s):
        if s.lstrip('-').isdigit(): return int(s)
        if s not in env: raise ValueError(f'Переменная {s} не определена')
        return env[s]
    def execute(nodes):
        nonlocal steps
        for i, op, *args in nodes:
            steps += 1
            if steps > 10000: raise ValueError('Превышен лимит операций')
            try:
                if op == 'set': env[args[0]] = value(args[1])
                elif op == 'add': env[args[1]] = value(args[1]) + value(args[0])
                elif op == 'print': output.append(str(value(args[0])))
                elif op == 'repeat':
                    for _ in range(args[0]):
                        steps += 1
                        if steps > 10000: raise ValueError('Превышен лимит операций')
                        execute(args[1])
            except ValueError as e: raise ValueError(f'Строка {i}: {e}') from None
    execute(nodes)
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
