"""Translate a bounded teaching subset of Python to NLang interpreter nodes."""
import ast

OPS = {ast.Add: 'add', ast.Sub: 'subtract', ast.Mult: 'multiply',
       ast.FloorDiv: 'divide', ast.Mod: 'mod'}
CMP = {ast.Gt: 'greater than', ast.Lt: 'less than', ast.Eq: 'equal to',
       ast.NotEq: 'not equal to', ast.GtE: 'at least', ast.LtE: 'at most'}


def fail(node):
    raise ValueError(f'Строка {node.lineno}: конструкция вне учебного Python')


def name(node):
    if not isinstance(node, ast.Name) or node.id in ('print', 'range'):
        fail(node)
    return node.id


def atom(node):
    if isinstance(node, ast.Name):
        return name(node)
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return str(node.value)
    if (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub)
            and isinstance(node.operand, ast.Constant) and type(node.operand.value) is int):
        return str(-node.operand.value)
    fail(node)


def simple_call(node, function):
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == function and len(node.args) == 1 and not node.keywords)


def instruction(node):
    line = node.lineno
    if isinstance(node, ast.Assign) and len(node.targets) == 1:
        target = name(node.targets[0])
        expr = node.value
        if isinstance(expr, ast.BinOp) and type(expr.op) in OPS:
            return line, 'binary', target, atom(expr.left), OPS[type(expr.op)], atom(expr.right)
        return line, 'set', target, atom(expr)
    if isinstance(node, ast.AugAssign) and type(node.op) in OPS:
        return line, 'binary', name(node.target), name(node.target), OPS[type(node.op)], atom(node.value)
    if isinstance(node, ast.Expr) and simple_call(node.value, 'print'):
        arg = node.value.args[0]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            return line, 'text', arg.value
        return line, 'print', atom(arg)
    if isinstance(node, ast.For) and not node.orelse and simple_call(node.iter, 'range'):
        return line, 'for', name(node.target), atom(node.iter.args[0]), block(node.body)
    if isinstance(node, (ast.If, ast.While)):
        test = node.test
        if (isinstance(test, ast.Compare) and len(test.ops) == 1 and type(test.ops[0]) in CMP
                and (isinstance(node, ast.If) or not node.orelse)):
            cond = atom(test.left), CMP[type(test.ops[0])], atom(test.comparators[0])
            return line, 'if' if isinstance(node, ast.If) else 'while', cond, block(node.body), block(node.orelse)
    fail(node)


def block(nodes):
    return [instruction(node) for node in nodes]


def python_nodes(source):
    try:
        tree = ast.parse(source)
        if sum(isinstance(n, ast.stmt) for n in ast.walk(tree)) > 200:
            raise ValueError('Максимум 200 команд')
        return block(tree.body)
    except SyntaxError as exc:
        raise ValueError(f'Строка {exc.lineno or 1}: {exc.msg}') from None
    except RecursionError:
        raise ValueError('Слишком сложное выражение') from None
