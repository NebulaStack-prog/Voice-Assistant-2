"""Portable classroom exercises contain only a statement and integer test cases."""
import json
from pathlib import Path
from PySide6.QtCore import QIODevice, QSaveFile
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from curriculum import Progress, Task
from engine import run


def parse_assignment(data):
    message = "Нужны условие, язык NLang или Python и от 2 до 10 пар целых чисел."
    if len(data) > 16000:
        raise ValueError("Размер задания не должен превышать 16 000 байт.")
    try:
        record = json.loads(data.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise ValueError(message) from None
    if not isinstance(record, dict) or set(record) != {"language", "question", "cases"}:
        raise ValueError(message)
    language, question, cases = record["language"], record["question"], record["cases"]
    if (language not in ("Python", "NLang") or not isinstance(question, str)
            or not 1 <= len(question.strip()) <= 1000 or not isinstance(cases, list)
            or not 2 <= len(cases) <= 10 or not all(
                isinstance(pair, list) and len(pair) == 2 and
                all(type(n) is int and abs(n) <= 999999999 for n in pair) for pair in cases)
            or len({pair[0] for pair in cases}) != len(cases)):
        raise ValueError(message)
    try:
        question.encode("utf-8")
    except UnicodeError:
        raise ValueError(message) from None
    py = language == "Python"
    x, y = cases[0]
    return Task("classroom", "Класс", language, "Напишите программу. Число x уже задано. Выведите одно число.",
                question.strip(), "", f"Пример. Для x = {x} нужно получить {y}.",
                "program", "print(x)" if py else "print x", py, tuple(map(tuple, cases)))


def make_assignment(source, py, question, values):
    cases = []
    for value in values:
        if len(cases) >= 10:
            raise ValueError("Допустимо до 10 проверок.")
        number = int(value)
        answer = run(f"x = {number}\n" + source, py).strip()
        if not answer.lstrip("-").isdecimal():
            raise ValueError("Эталон должен печатать ровно одно целое число.")
        cases.append([number, int(answer)])
    data = json.dumps(dict(language="Python" if py else "NLang", question=question,
                           cases=cases), ensure_ascii=False, indent=2).encode()
    parse_assignment(data)
    return data


def save(owner, data, name):
    path, _ = QFileDialog.getSaveFileName(owner, "Сохранить локально", name, "Файл (*." + name.split(".")[-1] + ")")
    if not path:
        return
    target = QSaveFile(path)
    if (not target.open(QIODevice.OpenModeFlag.WriteOnly) or target.write(data) != len(data)
            or not target.commit()):
        QMessageBox.warning(owner, "Не удалось записать файл", target.errorString())
    else:
        owner.pose("happy", "Сохранено")


def export_progress(owner):
    summary = Progress(owner.preferences).summary()
    save(owner, summary.encode("utf-8-sig"), "Прогресс.txt")


def create(owner):
    question, ok = QInputDialog.getMultiLineText(
        owner, "Задание для класса", "Код в редакторе служит эталоном. Переменную x задаёт проверка. Введите условие.")
    if not ok:
        return
    values, ok = QInputDialog.getText(owner, "Проверки", "Значения x через пробел, от 2 до 10 разных чисел", text="0 1 5")
    if not ok:
        return
    try:
        data = make_assignment(owner.editor.toPlainText(), owner.python_mode, question, values.split())
    except ValueError as exc:
        QMessageBox.warning(owner, "Проверьте программу и данные", str(exc))
        return
    save(owner, data, "Задание.json")


def load(owner):
    path, _ = QFileDialog.getOpenFileName(owner, "Задание преподавателя", "", "Задание (*.json)")
    if path:
        try:
            with Path(path).open("rb") as stream:
                task = parse_assignment(stream.read(16001))
        except (ValueError, OSError) as exc:
            QMessageBox.warning(owner, "Не удалось открыть задание", str(exc))
            return
        owner.study(task)
