"""Offline phone server lessons. No command execution or networking."""
import re
from typing import NamedTuple

from PySide6.QtCore import Qt, QTimer, QEvent
from nesty.ui.access import RoundedDialog, course_colors
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QProgressBar,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)


class Stage(NamedTuple):
    title: str
    context: str
    question: str
    console: str
    hint: str
    result: str
    choices: tuple = ()
    pattern: str = ""

    @property
    def task(self):
        return f"{self.context} {self.question}"


STAGES = (
    Stage("Кто отдаёт страницу?",
          "Цель курса – открыть на телефоне страницу с текстом «Привет!» без интернета. "
          "В терминале Termux запустим программу, которая отдаёт файлы по запросу. "
          "Браузер будет их запрашивать.",
          "Какая из этих программ играет роль сервера?",
          "Браузер → запрос → программа в Termux\nБраузер ← страница ← программа в Termux",
          "Сервер отвечает на запросы. Клиент отправляет их.",
          "Обе программы могут работать на одном телефоне. Отдельная виртуальная машина не нужна.",
          (("Браузер", "Браузер запрашивает страницу. Это клиент."),
           ("Программа в Termux", ""),
           ("Файл index.html", "Файл содержит текст. Отдаёт его программа."))),
    Stage("Подготовь Python",
          "Termux – приложение с командной строкой для Android. Печатай команды после знака $ без самого знака. "
          "В Python есть готовый веб-сервер. Пакеты устанавливает команда pkg install.",
          "Что введёшь для установки Python?",
          "$ python --version\npython: command not found",
          "После pkg install через пробел укажи имя пакета python.",
          "Теперь python --version показывает версию Python 3. На настоящем телефоне для установки нужен интернет.",
          (("python --version", "Эта команда проверяет версию уже установленной программы."),
           ("cd python", "cd открывает папку. Для установки нужен менеджер пакетов pkg."),
           ("pkg install python", ""))),
    Stage("Создай папку сайта",
          "Сервер отдаёт файлы из текущей папки. Для сайта выделим отдельную папку site. "
          "Команда mkdir создаёт папку, а cd переходит в неё.",
          "В каком порядке их выполнить?",
          "~   домашняя папка\nПапки site пока нет",
          "Сначала создай папку, затем войди в неё.",
          "Команда pwd покажет текущую папку. Путь должен заканчиваться на /site.",
          (("mkdir site  →  cd site", ""), ("cd site  →  mkdir site", "Сначала создай папку site. Войти в неё пока нельзя."),
           ("Только mkdir site", "Папка создана, но ты всё ещё в домашней папке."))),
    Stage("Напиши страницу",
          "В папке site создай главную страницу. Команда echo выводит текст, а знак > записывает его в файл. "
          "Команда ниже уже выполнена.",
          "Введи cat и имя файла, чтобы проверить результат.",
          "~/site $ echo 'Привет!' > index.html",
          "Введи cat, пробел и имя файла index.html.",
          "cat index.html вывела «Привет!». Сервер отдаст index.html при открытии корня сайта. "
          "Знак > перезаписывает файл, поэтому работай в новой папке.",
          pattern=r"cat\s+(?:\./)?index\.html"),
    Stage("Запусти сервер",
          "В папке site запускаем модуль Python http.server. Порт 8080 – номер, по которому браузер найдёт сервер. "
          "Адрес 127.0.0.1 означает «это устройство».",
          "Выбери окончание команды для доступа только с телефона на порту 8080.",
          "~/site $ python -m http.server …",
          "Сначала порт, затем --bind и адрес этого устройства.",
          "Полная команда показана выше. Пока она работает, оставь Termux открытым и переключись в браузер телефона.",
          (("8000 --bind 127.0.0.1", "Адрес верный, но браузер будет искать сервер на порту 8080."),
           ("8080 --bind 127.0.0.1", ""),
           ("8080 --bind 0.0.0.0", "Так сервер слушал бы все интерфейсы. Ограничь доступ самим телефоном."))),
    Stage("Открой сайт",
          "Браузер на телефоне должен показать страницу «Привет!».",
          "Введи http://, адрес из журнала, двоеточие и порт.",
          "Serving HTTP on 127.0.0.1 port 8080",
          "Введи http://127.0.0.1:8080 без пробелов.",
          "Браузер запросил главную страницу. Код 200 означает, что сервер успешно ответил.",
          pattern=r"(?i:http://(?:127\.0\.0\.1|localhost)):8080(?:/(?:index\.html)?)?"),
    Stage("Исправь ошибку",
          "После перезапуска порт изменился. В примере ИИ посоветовал старый адрес. "
          "Проверь его по журналу.",
          "Какой адрес теперь нужно ввести в браузере телефона?",
          "Журнал: Serving HTTP on 127.0.0.1 port 9000\nСовет ИИ: http://127.0.0.1:8080",
          "Измени только номер после двоеточия на 9000.",
          "При смене порта меняется и адрес страницы. Сверяй совет с тем, что сообщает программа.",
          pattern=r"(?i:http://(?:127\.0\.0\.1|localhost)):9000(?:/(?:index\.html)?)?"),
    Stage("Останови сервер",
          "Вернись в Termux. Пока сервер обслуживает запросы, приглашение $ не видно. "
          "Чтобы завершить процесс, отправь сигнал прерывания.",
          "Как это сделать?",
          "GET / HTTP/1.1   200 OK\nСервер работает",
          "Нажми Ctrl+C. В Termux можно использовать клавишу CTRL на дополнительной панели и букву C.",
          "Появилось приглашение $. Сервер остановлен, файл остался. Для повторного запуска в папке site "
          "повтори команду python из памятки и открой адрес в браузере телефона.",
          (("Закрыть вкладку", "Вкладка закрылась, но сервер в Termux работает."),
           ("Ctrl+C в Termux", ""), ("Обновить страницу", "Это отправит ещё один запрос."))),
)
KEY = "course/phone-server/"


def completed(prefs, i):
    return prefs.value(KEY + str(i), False, type=bool)


def check(index, answer):
    stage = STAGES[index]
    if stage.choices:
        return stage.choices[answer][1]
    value = answer.strip()
    if re.fullmatch(stage.pattern, value):
        return ""
    if index == 3:
        return "Нужно прочитать файл. Введи cat и имя файла через пробел."
    if not value.lower().startswith("http://"):
        return "Начни с http://. Сервер использует обычный HTTP."
    if value.split(":")[-1].split("/")[0] != ("8080" if index == 5 else "9000"):
        return "Проверь номер после двоеточия. Он должен совпадать с числом после port."
    return "Проверь адрес 127.0.0.1 и открой корень сайта без других путей."


class Mission(RoundedDialog):
    def __init__(self, owner, index=0):
        super().__init__(owner)
        self.owner = owner
        self.index = index
        self.setWindowTitle("Nesty · Сервер на телефоне")
        self.resize(680, 630)
        self.pending = False
        dark = owner.theme == "dark"
        bg = "#101c30" if dark else owner.bg
        ink, note, question, code = course_colors(bg)
        panel = "#091323" if dark else owner.bg
        size = round(16 * owner.factor)
        self.setStyleSheet(f"""
            QDialog, QWidget#page {{background:{bg};border-radius:22px;}}
            QLabel, QLineEdit, QPushButton {{font-size:{size}px; color:{owner.fg};}}
            QLabel#accent {{color:{ink};font-weight:bold;}}
            QLabel#task {{color:{note};}}
            QLabel#question {{color:{question};font-weight:bold;}}
            QLabel#headline {{color:{ink};font-size:{round(size*1.6)}px;font-weight:bold;}}
            QLabel#terminal, QLineEdit {{background:{panel};color:{code}; border:1px solid {ink};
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
        self.question = label("question")
        self.console = label("terminal")
        self.console.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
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
                         ("К карте · Esc", self.reject)):
            b = QPushButton(name.split(" · ")[0])
            b.setAccessibleName(name)
            b.setAutoDefault(False)
            b.clicked.connect(fn)
            row.addWidget(b)
            self.tools.append(b)
        for key, fn in (("F1", self.repeat), ("F3", self.hint)):
            QShortcut(key, self, activated=fn)
        for control in [*self.buttons, self.next, *self.tools]:
            control.installEventFilter(self)
        QShortcut("Ctrl+T", self, activated=self.reject)
        self.render()

    def render(self):
        self.pending = False
        self.stage = STAGES[self.index]
        self.banner.setText(f"СЕРВЕР НА ТЕЛЕФОНЕ   ·   СИМУЛЯЦИЯ   {self.index+1} / {len(STAGES)}")
        self.bar.setValue(self.index)
        self.title.setText(self.stage.title)
        self.task.setText(self.stage.context)
        self.question.setText(self.stage.question)
        self.console.setText(self.stage.console)
        self.feedback.setText("Команды учебные. На устройстве ничего не запускается." if not self.index else "")
        self.entry.clear()
        self.entry.setVisible(not self.stage.choices)
        label = "Команда для чтения файла" if self.index == 3 else "Адрес сайта"
        self.entry.setAccessibleName(label)
        self.entry.setPlaceholderText(label)
        for i, button in enumerate(self.buttons):
            button.setVisible(bool(self.stage.choices))
            if self.stage.choices:
                button.setText(self.stage.choices[i][0])
        self.next.setVisible(not self.stage.choices)
        self.next.setText("Проверить")
        self.tools[1].setEnabled(True)
        focus = self.buttons[0] if self.stage.choices else self.entry
        focus.setAccessibleDescription(self.stage.task + " " + self.stage.console)
        focus.setFocus()
        self.scroll.verticalScrollBar().setValue(0)
        if self.owner.narrate.isChecked():
            QTimer.singleShot(0, self, self.repeat)

    def repeat(self):
        if not self.isVisible():
            return
        if self.pending:
            self.owner.say(self.feedback.text() + ". " + self.console.text())
        else:
            options = ". ".join(text for text, _ in self.stage.choices)
            self.owner.say(f"{self.stage.task} {self.stage.console}. {options} {self.feedback.text()}")

    def message(self, text):
        self.feedback.setText(text)
        if self.owner.narrate.isChecked():
            self.owner.say(text)
        QTimer.singleShot(0, self, lambda: self.scroll.ensureWidgetVisible(self.feedback))

    def hint(self):
        if not self.pending:
            self.message(self.stage.hint)

    def submit(self, n=None):
        if self.pending:
            return
        error = check(self.index, n if self.stage.choices else self.entry.text())
        if error:
            self.message(error)
            self.entry.selectAll()
            return
        self.owner.preferences.setValue(KEY + str(self.index), True)
        self.pending = True
        self.bar.setValue(self.index+1)
        self.entry.hide()
        for b in self.buttons:
            b.hide()
        self.tools[1].setEnabled(False)
        self.next.setText("К карте" if self.index+1 == len(STAGES) else "Дальше")
        self.next.show()
        self.next.setFocus()
        self.console.setText((
            "Termux   →   Python   →   браузер телефона",
            "$ pkg install python\n$ python --version\nPython 3",
            "$ mkdir site\n$ cd site\n~/site $",
            "$ echo 'Привет!' > index.html\n$ cat index.html\nПривет!",
            "$ python -m http.server 8080 --bind 127.0.0.1\nServing HTTP on 127.0.0.1 port 8080",
            "HTTP 200 OK\nПривет!",
            "http://127.0.0.1:9000   →   200 OK",
            "Памятка · с нуля в Termux на Android\n"
            "pkg install python\nmkdir site\ncd site\necho 'Привет!' > index.html\ncat index.html\n"
            "python -m http.server 8080 --bind 127.0.0.1\n"
            "В браузере телефона: http://127.0.0.1:8080\nВ Termux: Ctrl+C",
        )[self.index])
        if self.index == len(STAGES)-1:
            self.title.setText("Памятка по запуску")
            self.task.setText("Используй новую папку. Знак > заменяет содержимое файла. "
                              "Открывай адрес на том же телефоне. F1 читает памятку.")
        self.next.setAccessibleDescription(self.stage.result)
        self.message(self.stage.result)

    def advance(self):
        if not self.pending:
            self.submit()
        elif self.index+1 == len(STAGES):
            self.accept()
        else:
            self.index += 1
            self.next.setAccessibleDescription("")
            self.render()

    def eventFilter(self, obj, event):
        if (event.type() == QEvent.Type.FocusIn and self.owner.narrate.isChecked() and
                event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason)):
            self.owner.say(obj.accessibleName() or obj.text())
        if (obj is self.entry and event.type() == QEvent.Type.KeyPress
                and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)):
            self.submit()
            return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        if (self.index == len(STAGES)-1 and not self.pending and event.key() == Qt.Key.Key_C
                and event.modifiers() == Qt.KeyboardModifier.ControlModifier):
            self.submit(1)
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            widget = self.focusWidget()
            if isinstance(widget, QPushButton):
                widget.click()
            return
        super().keyPressEvent(event)
