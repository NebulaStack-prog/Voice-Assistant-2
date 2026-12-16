"""Portable teacher courses. No executable payloads or automatic result uploads."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
                               QPlainTextEdit, QComboBox, QMessageBox, QFileDialog, QListWidget)
from nesty.academy import assignments

from nesty.ui.access import run_window


def field(value, limit=1200, optional=False):
    if not isinstance(value, str) or len(value) > limit or (not value.strip() and not optional):
        raise ValueError("Проверьте длину и заполнение текстовых полей.")
    value.encode("utf-8")
    return value.strip()


def validate(record):
    if not isinstance(record, dict):
        raise ValueError("Нужен файл курса Nesty.")
    if "language" in record:
        task = assignments.parse_assignment(json.dumps(record).encode())
        return {"title": "Класс", "lessons": [{"title": task.topic, "theory": task.lesson,
                "hints": [task.hint], "exercise": record}]}
    if set(record) != {"title", "lessons"}:
        raise ValueError("Нужны название и список уроков.")
    field(record["title"], 100)
    items = record["lessons"]
    if not isinstance(items, list) or not 1 <= len(items) <= 50:
        raise ValueError("Добавьте от 1 до 50 уроков.")
    for item in items:
        if not isinstance(item, dict) or set(item) != {"title", "theory", "hints", "exercise"}:
            raise ValueError("Проверьте структуру урока.")
        field(item["title"], 100)
        field(item["theory"], 3000)
        if not isinstance(item["hints"], list) or len(item["hints"]) > 5:
            raise ValueError("Допустимо до пяти подсказок.")
        for hint in item["hints"]:
            field(hint, 400)
        assignments.parse_assignment(json.dumps(item["exercise"], ensure_ascii=False).encode())
    return record


def read_course(path):
    with Path(path).open("rb") as stream:
        data = stream.read(1500001)
    if len(data) > 1500000:
        raise ValueError("Допустимый размер файла – 1,5 МБ.")
    try:
        return validate(json.loads(data.decode("utf-8-sig")))
    except (RecursionError, UnicodeError, json.JSONDecodeError):
        raise ValueError("Не удалось прочитать курс в формате JSON UTF-8.") from None


def tasks(record):
    fingerprint = sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()[:20]
    items = []
    for i, lesson in enumerate(record["lessons"]):
        original = assignments.parse_assignment(json.dumps(lesson["exercise"], ensure_ascii=False).encode())
        items.append(replace(original, unit=record["title"], topic=lesson["title"], key=f"class-{fingerprint}-{i}",
                             lesson=lesson["theory"] + "\n" + original.topic + ". Переменная x задана.",
                             hints=tuple(lesson["hints"])))
    return items


def open_course(owner):
    path, _ = QFileDialog.getOpenFileName(owner, "Курс или задание", "", "Nesty (*.json)")
    if path:
        try:
            course = tasks(read_course(path))
        except (ValueError, OSError) as exc:
            QMessageBox.warning(owner, "Ошибка чтения", str(exc))
            return
        owner.study(course)


def note(prefs, task, correct, reason):
    history = json.loads(prefs.value("activity/class", "[]"))
    reason = "выполнено" if correct else ("расхождение вывода" if "ожидалось" in reason else "ошибка программы")
    history.append(f"{task.unit} · {task.topic} · {reason}")
    prefs.setValue("activity/class", json.dumps(history[-100:], ensure_ascii=False))


class Builder(QDialog):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.setWindowTitle("Преподаватель · Конструктор курса")
        self.resize(690, 710)
        self.rows = []
        self.changed = False
        panel = QVBoxLayout(self)
        def control(label, widget):
            title = QLabel(label)
            title.setBuddy(widget)
            widget.setAccessibleName(label)
            panel.addWidget(title)
            panel.addWidget(widget)
            if isinstance(widget, QPlainTextEdit):
                widget.setTabChangesFocus(True)
                widget.setMinimumHeight(65)
            return widget
        self.title = control("Название курса", QLineEdit())
        self.list = control("Уроки · Enter для редактирования", QListWidget())
        self.list.setMinimumHeight(70)
        self.list.itemActivated.connect(self.edit)
        self.topic = control("Тема урока", QLineEdit())
        self.theory = control("Теория и пример", QPlainTextEdit())
        self.question = control("Условие задания", QLineEdit())
        self.hints = control("До пяти подсказок, по одной на строку", QPlainTextEdit())
        self.lang = control("Язык", QComboBox())
        self.lang.addItems(["NLang", "Python"])
        self.lang.setCurrentIndex(int(owner.python_mode))
        self.cases = control("Проверки, по строке на пару x и результат через пробел", QPlainTextEdit("1 2\n3 6"))
        for actions in [[("Добавить", self.append), ("Заменить", self.update_row), ("Удалить", self.remove)],
                        [("Импорт", self.load), ("Экспорт", self.export), ("Закрыть", self.reject)]]:
            line = QHBoxLayout()
            for title, action in actions:
                button = QPushButton(title)
                button.setAutoDefault(False)
                button.clicked.connect(action)
                line.addWidget(button)
            panel.addLayout(line)

    def edit(self, *args):
        index = self.list.currentRow()
        if index < 0:
            return
        row = self.rows[index]
        self.topic.setText(row["title"])
        self.theory.setPlainText(row["theory"])
        self.question.setText(row["exercise"]["question"])
        self.hints.setPlainText("\n".join(row["hints"]))
        self.lang.setCurrentText(row["exercise"]["language"])
        self.cases.setPlainText("\n".join(f"{x} {y}" for x, y in row["exercise"]["cases"]))
        self.topic.setFocus()

    def append(self, checked=False, replace=False):
        try:
            row = {"title": self.topic.text(), "theory": self.theory.toPlainText(),
                   "hints": [s.strip() for s in self.hints.toPlainText().splitlines() if s.strip()],
                   "exercise": {"language": self.lang.currentText(), "question": self.question.text(),
                                "cases": [list(map(int, line.split())) for line in
                                          self.cases.toPlainText().splitlines() if line.strip()]}}
            validate({"title": self.title.text(), "lessons": [row]})
            if len(self.rows) >= 50 and not replace:
                raise ValueError("Допустимо до 50 уроков.")
        except ValueError as exc:
            QMessageBox.warning(self, "Проверьте поля и пары чисел", str(exc))
            return
        if replace and self.list.currentRow() >= 0:
            self.rows[self.list.currentRow()] = row
            self.list.currentItem().setText(row["title"])
        else:
            self.rows.append(row)
            self.list.addItem(row["title"])
            self.list.setCurrentRow(len(self.rows)-1)
        self.changed = True
        self.list.setFocus()

    def update_row(self):
        if self.list.currentRow() >= 0:
            self.append(replace=True)

    def remove(self):
        i = self.list.currentRow()
        if i >= 0:
            self.list.takeItem(i)
            self.rows.pop(i)
            self.changed = True

    def load(self):
        path, _ = QFileDialog.getOpenFileName(self, "Импорт уроков", "", "Nesty (*.json)")
        if not path:
            return
        try:
            course = read_course(path)
            if len(self.rows)+len(course["lessons"]) > 50:
                raise ValueError("В сборнике не может быть больше 50 уроков.")
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Ошибка импорта", str(exc))
            return
        if not self.title.text():
            self.title.setText(course["title"])
        for row in course["lessons"]:
            self.rows.append(row)
            self.list.addItem(row["title"])
        self.changed = True

    def export(self):
        try:
            data = validate({"title": self.title.text(), "lessons": self.rows})
        except ValueError as exc:
            QMessageBox.warning(self, "Проверьте курс", str(exc))
            return
        if assignments.save(self.owner, json.dumps(data, ensure_ascii=False, indent=2).encode(), "Курс.json"):
            self.changed = False

    def reject(self):
        if self.changed and QMessageBox.question(self, "Изменения", "Закрыть без экспорта?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        super().reject()


def build(owner):
    dialog = Builder(owner)
    run_window(dialog, owner)
    dialog.deleteLater()
