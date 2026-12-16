"""Guided practice in a separate, unsaved workspace."""
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtTextToSpeech import QTextToSpeech
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QHBoxLayout,
                               QLabel, QPlainTextEdit, QPushButton, QVBoxLayout)
from nesty.editor.engine import run, trace
from nesty.ui.robot import Robot
from nesty.audio.voice import Listener


LESSONS = [
    ("Редактор", "Ctrl+E открывает редактор. Нажмите Ctrl+E, чтобы увидеть учебную программу. "
     "В основном окне эта же комбинация возвращает к роботу.", "Открыть", "Ctrl+E"),
    ("Голосовая команда", "Нажмите F8. После сигнала скажите «Открой редактор». "
     "Nesty слушает одну команду до шести секунд. Повторное F8 отменяет запись.", "Команда", "F8"),
    ("Запуск программы", "В первой строке икс получает значение пять. Вторая строка выводит икс. "
     "Нажмите Ctrl+R, чтобы запустить программу. Ctrl+L читает код.", "Запустить", "Ctrl+R"),
    ("Диктовка кода", "Нажмите F9 и после сигнала скажите «Создай переменную икс со значением пять». "
     "Проверьте строку. Enter подтвердит вставку, повторное F9 позволит попробовать ещё раз.", "Диктовать", "F9"),
    ("Отладка", "Нажимайте F7 по одному разу на каждую из трёх строк. "
     "Следите за значением икс. В редакторе Shift+F7 сбрасывает отладку.", "Один шаг", "F7"),
    ("Чтение документов", "Нажмите Ctrl+D для открытия учебного текста, затем Ctrl+L для чтения. "
     "В основном приложении после Ctrl+D нажмите Ctrl+O для выбора PDF, DOCX или текста.", "Открыть текст", "Ctrl+D"),
    ("Субтитры", "Нажмите Ctrl+M, затем F8 и произнесите фразу. Здесь микрофон остановится после первой фразы. "
     "В обычном режиме останавливайте субтитры клавишей F8 и сохраняйте текст через Ctrl+S.", "Субтитры", "Ctrl+M"),
    ("Личные настройки", "Нажмите F2 и выберите удобные настройки. Tab перемещает фокус, "
     "пробел меняет выбор. Нажмите Enter, чтобы применить настройки в Nesty.", "Настроить", "F2"),
]
SAMPLE = "set x to 5\nprint x"
DEBUG = "set x to 5\nx += 2\nprint x"
DOCUMENT = "Небольшой шаг тоже важен. Сегодня вы научились запускать код и читать документы."


class Instruction(QLabel):
    """Keep the complete prompt visible when text size or available width changes."""

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.width() > 0:
            self.setMinimumHeight(max(0, self.heightForWidth(self.width())))

    def setText(self, text):
        super().setText(text)
        if self.width() > 200:
            self.setMinimumHeight(max(0, self.heightForWidth(self.width())))


class Academy(QDialog):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.course_requested = False
        self.prefs = owner.preferences
        self.done_ids = set(self.prefs.value("academy/passed", "", type=str).split(",")) - {""}
        self.resume = max(1, min(8, self.prefs.value("academy/current", 1, type=int)))
        self.worker = None
        self.cancelled = False
        self.index = 0
        self.setWindowTitle("Nesty · Знакомство с интерфейсом")
        self.setStyleSheet("""
            QDialog { background: #101b2c; }
            QLabel#heading { font-size: 22px; font-weight: bold; }
            QLabel#progress { color: #74eade; font-weight: bold; }
            QLabel#task { font-size: 16px; }
            QComboBox, QComboBox QAbstractItemView {background:#223651; color:white; padding:5px;}
            QCheckBox::indicator { width:15px; height:15px; border:2px solid #93aac5; border-radius:4px; background:#101b2c; }
            QCheckBox::indicator:checked { background:#74eade; border:3px solid #416366; }
            QComboBox[keyboardFocus=true]:focus, QCheckBox[keyboardFocus=true]:focus {border:2px solid #ffca60;}
        """)
        self.setStyleSheet(self.styleSheet().replace("#101b2c", owner.bg).replace("#223651", owner.bg)
                           .replace("#74eade", owner.fg).replace("color:white", "color:"+owner.fg)
                           .replace("#ffca60", owner.focus_color))
        self.resize(min(620, self.screen().availableGeometry().width()), 480)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 14, 20, 16)
        layout.setSpacing(8)
        head = QHBoxLayout()
        self.avatar = Robot()
        self.avatar.setFixedSize(66, 66)
        self.avatar.animate(owner.motion.isChecked())
        head.addWidget(self.avatar)
        labels = QVBoxLayout()
        self.progress = QLabel()
        self.progress.setObjectName("progress")
        self.title = QLabel()
        self.title.setObjectName("heading")
        labels.addWidget(self.progress)
        labels.addWidget(self.title)
        head.addLayout(labels, 1)
        layout.addLayout(head)
        self.menu = QComboBox()
        self.menu.setAccessibleName("Выбрать или повторить урок")
        self.menu.addItem("Знакомство и выбор режима")
        for i, lesson in enumerate(LESSONS, 1):
            self.menu.addItem(f"{i}. {lesson[0]}")
        self.menu.activated.connect(self.show_lesson)
        layout.addWidget(self.menu)
        self.task = Instruction()
        self.task.setObjectName("task")
        self.task.setWordWrap(True)
        self.task.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.task)
        self.practice = QPlainTextEdit()
        self.practice.setReadOnly(True)
        self.practice.setTabChangesFocus(True)
        self.practice.setAccessibleName("Учебный пример")
        self.practice.setMinimumHeight(72)
        layout.addWidget(self.practice, 1)
        self.modes = []
        for label, option in [("Голосовой · читать результаты", owner.auto),
                              ("Визуальный · крупный текст", owner.large),
                              ("Контрастный редактор", owner.contrast),
                              ("Замедленное чтение", owner.slow)]:
            check = QCheckBox(label)
            check.setChecked(option.isChecked())
            check.toggled.connect(self.preview)
            self.modes.append((check, option))
            layout.addWidget(check)
        self.message = Instruction()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        self.message.setStyleSheet("color:"+owner.fg)
        layout.addWidget(self.message)
        layout.addStretch()
        self.narration = QCheckBox("Озвучивать обучение")
        self.narration.setChecked(self.prefs.value("academy/sound", True, type=bool))
        self.narration.toggled.connect(self.sound_changed)
        layout.addWidget(self.narration)
        actions = QHBoxLayout()
        layout.addLayout(actions)
        self.action = self.button(actions, "", self.perform)
        self.skip = self.button(actions, "Пропустить", self.advance)
        self.next = self.button(actions, "Далее", self.proceed)
        self.next.setObjectName("primary")
        self.next.setDefault(True)
        self.footer = QLabel("F1 · Повторить     Ctrl+Shift+S · Тишина     Esc · Выйти")
        self.footer.setStyleSheet("color:"+owner.fg)
        self.footer.setWordWrap(True)
        layout.addWidget(self.footer)
        for key in ("Ctrl+E", "F8", "Ctrl+R", "F9", "F7", "Ctrl+D", "Ctrl+M", "F2", "Ctrl+L", "F6"):
            QShortcut(QKeySequence(key), self, activated=lambda k=key: self.handle(k))
        for key, fn in [("F1", self.repeat), ("Ctrl+Shift+S", owner.speech.stop),
                        ("Ctrl+Right", self.advance), ("Ctrl+T", self.open_course),
                        ("Ctrl+Shift+M", owner.toggle_silence)]:
            QShortcut(QKeySequence(key), self, activated=fn)
        self.preview()
        self.show_lesson(0, announce=False)

    def open_course(self):
        self.course_requested = True
        self.accept()

    def button(self, row, text, slot):
        b = QPushButton(text)
        b.setAutoDefault(False)
        b.clicked.connect(slot)
        row.addWidget(b)
        return b

    def preview(self):
        large = self.modes[1][0].isChecked()
        contrast = self.modes[2][0].isChecked()
        factor = self.owner.factor
        self.practice.setStyleSheet(f"font-size:{round((20 if large else 16)*factor)}px;" +
                                    ("background:black;color:white" if contrast else self.owner.field_colors()))
        self.task.setStyleSheet(f"font-size:{round((19 if large else 16)*factor)}px;")
        if self.task.width() > 200:
            self.task.setMinimumHeight(max(0, self.task.heightForWidth(self.task.width())))

    def apply_modes(self):
        for check, option in self.modes:
            option.setChecked(check.isChecked())

    def sound_changed(self, on):
        self.prefs.setValue("academy/sound", on)
        if on:
            self.repeat()
        else:
            self.owner.speech.stop()

    def speak(self, text):
        if self.narration.isChecked() and self.worker is None:
            if self.owner.silent.isChecked():
                return
            if self.owner.speech.state() == QTextToSpeech.State.Error:
                self.footer.setText("Нет системного голоса. F1 · Повторить    Esc · Выйти")
            else:
                keys = {"Ctrl+T": "контрол тэ", "Ctrl+Shift+S": "контрол шифт эс", "Ctrl+H": "контрол эйч",
                        "Ctrl+E": "контрол и", "Ctrl+R": "контрол эр", "Ctrl+D": "контрол ди",
                        "Ctrl+M": "контрол эм", "Ctrl+L": "контрол эл", "Ctrl+O": "контрол о",
                        "Ctrl+S": "контрол эс", "Ctrl+→": "контрол и стрелка вправо",
                        "Shift+F7": "шифт эф семь", "Enter": "энтер", "Escape": "эскейп",
                        "Tab": "таб", "F1": "эф один", "F2": "эф два", "F7": "эф семь",
                        "F8": "эф восемь", "F9": "эф девять"}
                for key, spoken in keys.items():
                    text = text.replace(key, spoken)
                self.owner.say(text)

    def repeat(self):
        extra = self.message.text()
        if self.index == 0 and self.resume > 1:
            extra = f"Продолжим с урока {self.resume}. " + extra
        self.speak(self.title.text() + ". " + self.task.text() + " " + extra)

    def show_lesson(self, index, announce=True):
        if self.worker:
            return
        self.owner.speech.stop()
        self.index = index
        self.passed = False
        self.stage = 0
        self.pending = None
        self.menu.setCurrentIndex(index if index <= 8 else -1)
        self.menu.setPlaceholderText("Выбрать урок для повтора")
        self.practice.clear()
        self.practice.hide()
        self.action.setVisible(1 <= index <= 8)
        self.skip.setVisible(index <= 8)
        self.skip.setText("Пропустить" if index == 0 else "Пропустить урок")
        self.next.setText("Далее")
        self.message.clear()
        self.avatar.pose("curious" if index else "hello")
        for check, option in self.modes:
            check.setVisible(index == 0)
            check.setChecked(option.isChecked())
        self.progress.setText(f"NESTY ACADEMY    /    Пройдено {len(self.done_ids)} из 8")
        if index == 0:
            self.title.setText("Привет! Я Nesty")
            self.task.setText("Ctrl+T открывает курс информатики и программирования. "
                              "Enter – знакомство с интерфейсом. F1 повторяет подсказку. "
                              "Ctrl+Shift+S останавливает речь. Ctrl+H вернёт к урокам.")
            self.next.setText("Начать" if self.resume == 1 else f"Продолжить с урока {self.resume}")
            self.message.setText("Ctrl+Shift+M отключает встроенную речь для экранного диктора.")
        elif index == 9:
            self.title.setText("Практика завершена")
            missed = [str(i) for i in range(1, 9) if str(i) not in self.done_ids]
            self.resume = int(missed[0]) if missed else 1
            self.prefs.setValue("academy/current", self.resume)
            self.task.setText(("Остались уроки " + ", ".join(missed) + ". " if missed else "Пройдены все восемь уроков. ")
                              + "Выберите урок в списке для повтора или нажмите Enter, чтобы выйти. После выхода Ctrl+T открывает курс.")
            self.next.setText("Завершить")
            self.avatar.pose("happy")
        else:
            self.prefs.setValue("academy/current", index)
            title, instruction, label, key = LESSONS[index - 1]
            self.title.setText(f"{index}. {title}")
            self.task.setText(instruction)
            self.action.setText(f"{label} · {key}")
            self.message.setText("Ctrl+→ пропускает урок. Примеры не меняют ваши файлы.")
            if index in (3, 5):
                self.display(SAMPLE if index == 3 else DEBUG)
            if index == 5:
                self.steps = trace(DEBUG)
        self.next.setFocus()
        if announce:
            self.repeat()

    def display(self, text):
        self.practice.setPlainText(text)
        self.practice.show()

    def feedback(self, text):
        self.message.setText(text)
        self.speak(text)

    def success(self, text):
        self.passed = True
        self.done_ids.add(str(self.index))
        self.prefs.setValue("academy/passed", ",".join(sorted(self.done_ids)))
        self.prefs.setValue("academy/current", min(self.index + 1, 8))
        self.progress.setText(f"NESTY ACADEMY    /    Пройдено {len(self.done_ids)} из 8")
        self.avatar.pose("happy")
        self.next.setText("Далее")
        self.action.hide()
        self.skip.hide()
        self.next.setFocus()
        self.feedback(text + " Enter – дальше.")

    def advance(self):
        if self.worker:
            return
        if self.index in (0, 9):
            self.reject()
        else:
            self.show_lesson(self.index + 1)

    def proceed(self):
        if self.worker:
            return
        if self.index == 0:
            self.apply_modes()
            self.show_lesson(self.resume)
        elif self.passed or self.index == 9:
            self.advance()
        elif self.index == 4 and self.pending:
            if self.pending == "set x to 5":
                self.success("Переменная икс создана. Её значение пять.")
            else:
                self.feedback("Нужна переменная икс со значением пять. Повторите F9.")
        elif self.index == 8 and self.stage:
            self.apply_modes()
            self.success("Настройки сохранены. Их можно изменить через F2.")
        else:
            self.repeat()

    def perform(self):
        if self.worker:
            self.cancel_mic()
        elif self.index == 6 and self.stage:
            self.handle("Ctrl+L")
        elif self.index == 7 and self.stage:
            self.handle("F8")
        elif self.index == 8 and self.stage:
            self.proceed()
        elif 1 <= self.index <= 8:
            self.handle(LESSONS[self.index - 1][3])

    def handle(self, key):
        if self.worker:
            if key in ("F8", "F9"):
                self.cancel_mic()
            return
        if not 1 <= self.index <= 8 or self.passed:
            return
        if key in ("Ctrl+L", "F6") and not self.practice.isHidden():
            if self.index == 6 and key == "Ctrl+L":
                self.success(DOCUMENT)
            else:
                self.speak(self.practice.toPlainText())
            return
        if self.index == 7 and self.stage and key == "F8":
            self.listen("captions")
            return
        if key != LESSONS[self.index - 1][3]:
            self.feedback("Попробуйте ещё раз. " + self.task.text())
            return
        if self.index == 1:
            self.display(SAMPLE)
            self.success("Редактор открыт. В нём две строки.")
        elif self.index == 2:
            self.listen("command")
        elif self.index == 3:
            self.success("Программа вывела " + run(SAMPLE) + ".")
        elif self.index == 4:
            self.pending = None
            self.next.setText("Далее")
            self.listen("dictate")
        elif self.index == 5:
            number, env, output, _ = next(self.steps)
            self.display(DEBUG + f"\n\nx = {env['x']}")
            text = f"Строка {number}. Икс равен {env['x']}."
            if output:
                self.success(text + " Вывод " + output[-1] + ".")
            else:
                self.feedback(text + " Нажмите F7.")
        elif self.index == 6:
            self.stage = 1
            self.display(DOCUMENT)
            self.action.setText("Читать · Ctrl+L")
            self.feedback("Текст открыт. Нажмите Ctrl+L.")
        elif self.index == 7:
            self.stage = 1
            self.action.setText("Начать · F8")
            self.feedback("Нажмите F8 и скажите несколько слов.")
        elif self.index == 8:
            self.stage = 1
            for check, option in self.modes:
                check.show()
            self.action.setText("Применить")
            self.modes[0][0].setFocus()
            self.feedback("Выберите настройки и нажмите Enter.")

    def listen(self, mode):
        self.owner.speech.stop()
        self.practice.hide()
        self.cancelled = False
        self.transcript = ""
        self.worker = Listener(self)
        self.worker.mode = mode
        self.worker.single_caption = True
        self.worker.listening.connect(self.ready)
        self.worker.caption.connect(self.caption)
        self.worker.finished.connect(self.heard)
        self.menu.setEnabled(False)
        self.skip.setEnabled(False)
        self.message.setText("Подготовка микрофона…")
        self.action.setText("Отменить")
        self.worker.start()

    def ready(self):
        if self.worker and not self.cancelled:
            self.message.setText("Слушаю одну фразу…")
            QApplication.beep()

    def caption(self, text, final):
        if text and not self.cancelled:
            self.display(text)
            if final:
                self.transcript = text

    def cancel_mic(self):
        if self.worker:
            self.cancelled = True
            self.worker.requestInterruption()

    def heard(self):
        QApplication.beep()
        worker = self.worker
        self.worker = None
        worker.deleteLater()
        if not self.isVisible():
            return
        self.menu.setEnabled(True)
        self.skip.setEnabled(True)
        self.action.setText({2: "Команда · F8", 4: "Диктовать · F9", 7: "Начать · F8"}[self.index])
        if self.cancelled:
            self.feedback("Микрофон выключен. Можно повторить упражнение.")
        elif self.index == 2 and worker.action == "editor":
            self.display(SAMPLE)
            self.success("Команда распознана. Редактор открыт.")
        elif self.index == 4 and worker.action:
            self.pending = worker.action
            self.display(self.pending)
            self.next.setText("Вставить")
            self.feedback("Распознано " + self.pending + ". Enter подтверждает, F9 повторяет.")
        elif self.index == 7 and self.transcript:
            self.success("Ваши субтитры. " + self.transcript)
        else:
            self.avatar.pose("error")
            reason = worker.message if not worker.action and self.index != 7 else "Попробуйте ещё раз"
            if self.index == 7 and "F1" in worker.message:
                reason = worker.message
            self.feedback(reason + ". " + self.task.text())

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.cancel_mic()

    def done(self, result):
        self.cancel_mic()
        if self.worker:
            self.owner.cancel_background(self.worker)
        self.owner.speech.stop()
        self.prefs.setValue("academy/seen", True)
        self.prefs.sync()
        super().done(result)
