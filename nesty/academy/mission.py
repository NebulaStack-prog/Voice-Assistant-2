"""Offline demo. Only a bounded arithmetic expression reaches the teaching interpreter."""
import re
from typing import NamedTuple

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QProgressBar,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from nesty.editor.engine import run


class Stage(NamedTuple):
    title: str
    task: str
    console: str
    hint: str
    # Empty feedback marks the correct action.
    choices: tuple = ()


STAGES = (
    Stage("Подготовь сайт", "На старом Pixel есть папка site с главной страницей. "
          "Терминал открыт в домашней папке. Перейди в папку сайта.",
          "~/site/index.html     Привет с Pixel!\n~ $",
          "Команда cd меняет текущую папку. После неё укажи имя папки.",
          (("ls", "ls показывает список файлов. Текущая папка осталась прежней."),
           ("cd site", ""),
           ("cd index.html", "index.html – файл. Перейди в папку, где он лежит."))),
    Stage("Вычисли порт", "Порт – номер, по которому браузер находит программу. "
          "Порт 8000 занят. Запусти расчёт на Python для порта на 80 больше. "
          "Введи выражение вместо пропуска.",
          "port = ___\nprint(port)", "Сложи два числа знаком плюс. Введи 8000 + 80."),
    Stage("Запусти сервер", "Python уже установлен. Открой сайт только на самом телефоне. "
          "Адрес 127.0.0.1 означает «это устройство». Выбери команду с вычисленным портом.",
          "~/site $   port = 8080\n$ python -m http.server …",
          "Нужны порт 8080 и параметр --bind 127.0.0.1.",
          (("8000 --bind 127.0.0.1", "Порт 8000 занят. Проверь результат расчёта."),
           ("8080 --bind 0.0.0.0", "Так сервер слушал бы все сетевые интерфейсы. Ограничь его телефоном."),
           ("8080 --bind 127.0.0.1", ""))),
    Stage("Проверь совет ИИ", "Пример ответа ИИ «Сайт на порту 8000». "
          "Сверь совет с журналом. Введи полный адрес сайта в браузере телефона.",
          "Serving HTTP on 127.0.0.1 port 8080\nБраузер Pixel     http://127.0.0.1:8000",
          "После http:// введи адрес из журнала, двоеточие и порт. Получится http://127.0.0.1:8080"),
    Stage("Заверши сеанс", "Страница открылась. Код 200 означает, что запрос выполнен. "
          "Вернись в терминал и выбери, как остановить сервер.",
          "GET /   HTTP 200 OK\nПривет с Pixel!",
          "В терминале Ctrl+C прерывает работающую программу.",
          (("Закрыть вкладку", "Браузер закрыл страницу, но сервер продолжает работать."),
           ("Ctrl+C в терминале", ""),
           ("Обновить страницу", "Сервер получил ещё один запрос и снова ответил кодом 200."))),
)
RESULT = Stage("Сайт ответил!", "Ты подготовил папку, вычислил порт на Python, запустил сервер, "
               "проверил совет ИИ по журналу и остановил процесс. Теперь попробуй написать "
               "свою программу в курсе Nesty.",
               "Pixel   →   127.0.0.1:8080   →   HTTP 200 OK\nСервер остановлен · Порт 8080 свободен", "")
KEY = "course/pixel-demo-v1"


def check(index, answer):
    stage = STAGES[index]
    if stage.choices:
        return stage.choices[answer][1]
    value = answer.strip()
    if index == 1:
        if not re.fullmatch(r"[0-9]{1,6} *[+*-] *[0-9]{1,6}", value):
            return "Введи два целых числа и знак действия между ними, например 10 + 5."
        try:
            result = run(f"port = {value}\nprint(port)", python=True)
        except ValueError:
            return "Проверь запись чисел. Убери лишние нули в начале."
        return "" if result == "8080" else f"Python вывел {result}. Нужно на 80 больше 8000."
    if re.fullmatch(r"http://(127\.0\.0\.1|localhost):8080(/(index\.html)?)?", value, re.I):
        return ""
    if ":8000" in value:
        return "На порту 8000 работает другая программа. Прочитай последнюю строку запуска."
    return "Проверь протокол http, адрес устройства и номер порта. Открой корень сайта."


class Mission(QDialog):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.course_requested = False
        self.setWindowTitle("Nesty · Сервер на Pixel")
        self.resize(650, 596)
        try:
            self.index = max(0, min(len(STAGES), int(owner.preferences.value(KEY, 0))))
        except (ValueError, TypeError):
            self.index = 0
        self.pending = False
        dark = owner.theme == "dark"
        bg = "#101c30" if dark else owner.bg
        ink = "#74eade" if dark else owner.fg
        panel = "#091323" if dark else owner.bg
        size = round(16 * owner.factor)
        self.setStyleSheet(f"""
            QDialog, QWidget#page {{background:{bg};}}
            QLabel, QLineEdit, QPushButton {{font-size:{size}px; color:{owner.fg};}}
            QLabel#accent {{color:{ink};font-weight:bold;}}
            QLabel#headline {{font-size:{round(size*1.6)}px;font-weight:bold;}}
            QLabel#terminal, QLineEdit {{background:{panel};color:{ink}; border:1px solid {ink};
                border-radius:12px; padding:14px; font-family:Consolas,monospace;}}
            QLineEdit:focus, QPushButton:focus {{border:2px solid {owner.focus_color};}}
            QProgressBar {{border:0; background:{panel}; border-radius:4px;}}
            QProgressBar::chunk {{background:{ink};border-radius:4px;}}
            QPushButton {{padding:8px;}}
            QPushButton#go {{background:{ink};color:{bg};}}
            QPushButton#go:focus {{border:3px solid {owner.focus_color};}}
        """)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        QVBoxLayout(self).addWidget(scroll)
        page = QWidget()
        page.setObjectName("page")
        scroll.setWidget(page)
        self.scroll = scroll
        box = QVBoxLayout(page)
        box.setContentsMargins(18, 12, 18, 12)
        box.setSpacing(10)

        def label(name):
            item = QLabel()
            item.setTextFormat(Qt.TextFormat.PlainText)
            item.setWordWrap(True)
            item.setObjectName(name)
            box.addWidget(item)
            return item

        self.banner = label("accent")
        self.bar = QProgressBar()
        self.bar.setRange(0, len(STAGES))
        self.bar.setAccessibleName("Выполнено шагов")
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        box.addWidget(self.bar)
        self.title = label("headline")
        self.task = label("task")
        self.console = label("terminal")
        self.entry = QLineEdit()
        self.entry.setMaxLength(80)
        self.entry.installEventFilter(self)
        box.addWidget(self.entry)
        self.buttons = []
        for i in range(3):
            button = QPushButton()
            button.setAutoDefault(False)
            button.clicked.connect(lambda _, n=i: self.submit(n))
            box.addWidget(button)
            self.buttons.append(button)
        self.feedback = label("accent")
        self.feedback.setAccessibleDescription("Подсказка или результат проверки")
        self.track = label("terminal")
        self.track.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addStretch()
        self.next = QPushButton()
        self.next.setObjectName("go")
        self.next.setAutoDefault(False)
        self.next.clicked.connect(self.advance)
        box.addWidget(self.next)
        row = QVBoxLayout() if owner.factor > 1.3 or self.screen().availableGeometry().width() < 600 else QHBoxLayout()
        box.addLayout(row)
        self.tools = []
        for name, fn in (("Озвучить · F1", self.repeat), ("Подсказка · F3", self.hint),
                         ("Выйти · Esc", self.reject)):
            b = QPushButton(name)
            b.setAutoDefault(False)
            b.clicked.connect(fn)
            row.addWidget(b)
            self.tools.append(b)
        for key, fn in (("F1", self.repeat), ("F3", self.hint)):
            QShortcut(key, self, activated=fn)
        for control in [*self.buttons, self.next, *self.tools]:
            control.installEventFilter(self)
        self.render()

    def render(self):
        self.pending = False
        self.tools[1].setEnabled(True)
        done = self.index == len(STAGES)
        self.stage = RESULT if done else STAGES[self.index]
        self.banner.setText(f"NESTY   /   СЕРВЕР НА PIXEL     ·     СИМУЛЯЦИЯ     {min(self.index+1, 5)} / 5")
        self.bar.setValue(self.index)
        self.title.setText(self.stage.title)
        self.task.setText(self.stage.task)
        self.console.setText(self.stage.console)
        self.feedback.setText("Работаем офлайн. Команды не меняют устройство." if not self.index else "")
        self.track.show()
        self.track.setText(("Pixel   →   ~/site   →   index.html",
                            "Папка ~/site открыта    ·    8000 занят",
                            "Python    →    8080    ·    Сервер выключен",
                            "Pixel    ·    Сервер работает    ·    Порт 8080",
                            "Браузер    →    GET /    →    200 OK",
                            "Миссия пройдена    ·    5 из 5")[self.index])
        self.entry.clear()
        self.entry.setVisible(not done and not self.stage.choices)
        self.entry.setAccessibleName("Выражение Python" if self.index == 1 else "Адрес сайта")
        self.entry.setPlaceholderText("Выражение Python" if self.index == 1 else "http://…")
        for i, button in enumerate(self.buttons):
            show = i < len(self.stage.choices)
            button.setVisible(show)
            if show:
                button.setText(self.stage.choices[i][0])
        self.next.setVisible(not self.stage.choices)
        self.next.setText("Открыть курс" if done else "Проверить")
        self.tools[1].setText("Пройти заново · F3" if done else "Подсказка · F3")
        focus = self.next if done else self.buttons[0] if self.stage.choices else self.entry
        focus.setFocus()
        self.scroll.ensureWidgetVisible(focus)
        QTimer.singleShot(0, self, self.repeat)

    def repeat(self):
        if self.isVisible():
            if self.pending:
                self.owner.say(self.feedback.text())
                return
            options = ". ".join(text for text, _ in self.stage.choices)
            self.owner.say(". ".join((self.banner.text(), self.title.text(), self.task.text(),
                                     self.console.text(), options, self.feedback.text(),
                                     "Tab для выбора. Enter для подтверждения. F3 – " +
                                     ("повторить" if self.stage == RESULT else "подсказка"))))

    def message(self, text):
        self.feedback.setText(text)
        self.owner.say(text)
        QTimer.singleShot(0, self, lambda: self.scroll.ensureWidgetVisible(self.feedback))

    def hint(self):
        if self.stage == RESULT:
            self.index = 0
            self.owner.preferences.setValue(KEY, 0)
            self.render()
        elif not self.pending:
            self.message(self.stage.hint)

    def submit(self, n=None):
        if self.pending or self.stage == RESULT:
            return
        answer = n if self.stage.choices else self.entry.text()
        error = check(self.index, answer)
        if error:
            self.message(error)
            return
        self.index += 1
        self.owner.preferences.setValue(KEY, self.index)
        if self.index == len(STAGES):
            self.render()
            return
        self.pending = True
        self.track.hide()
        self.bar.setValue(self.index)
        self.entry.hide()
        for b in self.buttons:
            b.hide()
        self.next.setText("Дальше")
        self.next.show()
        self.next.setFocus()
        self.tools[1].setEnabled(False)
        self.message(("Папка открыта. Теперь сервер сможет найти index.html.",
                      "Python вывел 8080. Используй этот порт при запуске.",
                      "Сервер слушает 127.0.0.1 на порту 8080.",
                      "HTTP 200 OK. Браузер получил страницу «Привет с Pixel!»")[self.index-1]
                     + " Нажми Enter для продолжения.")

    def advance(self):
        if self.pending:
            self.render()
        elif self.stage == RESULT:
            self.course_requested = True
            self.accept()
        else:
            self.submit()

    def eventFilter(self, obj, event):
        if (event.type() == QEvent.Type.FocusIn and
                event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason)):
            self.owner.say(obj.accessibleName() or obj.text())
        if (obj is self.entry and event.type() == QEvent.Type.KeyPress
                and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)):
            self.submit()
            return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        if self.index == 4 and not self.pending and event.key() == Qt.Key.Key_C and event.modifiers() == Qt.KeyboardModifier.ControlModifier:
            self.submit(1)
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            widget = self.focusWidget()
            if isinstance(widget, QPushButton):
                widget.click()
            return
        super().keyPressEvent(event)
