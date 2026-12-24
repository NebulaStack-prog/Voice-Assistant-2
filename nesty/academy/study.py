"""Accessible, non-destructive course workspace with local practice and self-check."""
import random
from PySide6.QtCore import QEvent, Qt, QTimer, QRectF
from nesty.ui.access import RoundedDialog, course_colors
from PySide6.QtGui import QFont, QTextCharFormat, QPainter, QColor, QPen, QRadialGradient, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QComboBox, QToolButton, QGridLayout, QHBoxLayout,
                               QLabel, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget, QStackedWidget)
from nesty.academy.route import Route
from nesty.rl.practice import Practice, LABELS, LIMIT
from nesty.academy.curriculum import CATALOG as COURSE, INDEX as BY_KEY, Progress, explanation, Task
from nesty.audio.dictation import tokens
from nesty.editor.engine import spoken_code
from nesty.academy.answers import judge
from nesty.editor.studio import narrate_source
from nesty.audio.voice import Listener


class Answer(QPlainTextEdit):
    def keyPressEvent(self, event):
        if self.single and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.submit()
        else:
            super().keyPressEvent(event)


class Study(RoundedDialog):
    def __init__(self, owner, mode="continue"):
        super().__init__(owner)
        self.owner = owner
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowIcon(owner.windowIcon())
        self.collection = mode if isinstance(mode, list) else []
        if self.collection:
            mode = self.collection[0]
        self.custom = isinstance(mode, Task)
        self.progress = Progress(owner.preferences)
        self.next_mode = None
        self.smart = Practice(self.progress) if mode == "smart" else None
        self.practice_finished = False
        self.worker = self.task = None
        self.drafts = {t.key: owner.preferences.value("answers/"+t.key, "", type=str)
                       for t in COURSE if owner.preferences.contains("answers/"+t.key)}
        self.assisted = {t.key for t in COURSE if owner.preferences.contains("assisted/"+t.key)}
        self.save_timer = QTimer(self, singleShot=True, interval=500)
        self.save_timer.timeout.connect(self.persist)

        self.exam = []
        self.answers = []
        self.exam_finished = False
        narrow = self.screen().availableGeometry().width() < 450*owner.factor
        self.setMinimumSize(220 if narrow else 400, 460)
        self.setWindowTitle("Nesty · Курс информатики и программирования")
        self.setStyleSheet("""
            QDialog {background:transparent;}
            QLabel#heading {font-size:21px; font-weight:bold; color:#8ef6e3;}
            QComboBox {background:#20324d; padding:8px; border:1px solid #536984; border-radius:8px;}
            QComboBox QAbstractItemView {background:#132238; selection-background-color:#376688;}
            QProgressBar {background:#283c56; border:0; border-radius:4px;}
            QProgressBar::chunk {background:#71e8d1; border-radius:4px;}
            QComboBox[keyboardFocus=true]:focus, QPushButton[keyboardFocus=true]:focus, QPlainTextEdit[keyboardFocus=true]:focus {border:2px solid #ffcd68;}
        """)
        self.setStyleSheet(self.styleSheet().replace("#0d192b", owner.bg).replace("#20324d", owner.bg)
                           .replace("#132238", owner.bg).replace("#8ef6e3", owner.fg)
                           .replace("#ffcd68", owner.focus_color) +
                           f"QPlainTextEdit[keyboardFocus=true]:focus {{border:2px solid {owner.field_focus()};}}")
        area = self.screen().availableGeometry()
        self.resize(min(980, area.width()-24), min(760, area.height()-48))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(19, 16, 19, 17)
        layout.setSpacing(4)
        top = QVBoxLayout() if narrow else QHBoxLayout()
        self.heading = QLabel("NESTY   /   Практика")
        self.heading.setObjectName("heading")
        self.heading.setWordWrap(True)
        self.heading.setStyleSheet(f"font-size:{round(19*owner.factor)}px")
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        header = QHBoxLayout()
        header.addWidget(self.heading)
        self.course_button = QToolButton()
        self.course_button.hide()
        header.addWidget(self.course_button)
        header.addStretch()
        top.addLayout(header)
        top.addStretch()
        self.points = QLabel()
        self.points.setWordWrap(True)
        top.addWidget(self.points)
        close = QPushButton("×")
        close.setFixedSize(round(33*owner.factor), round(33*owner.factor))
        close.setAccessibleName("Закрыть курс")
        close.setStyleSheet("padding:0;font-size:19px")
        close.setAutoDefault(False)
        close.clicked.connect(self.accept)
        top.addWidget(close)
        layout.addLayout(top)
        self.bar = QProgressBar()
        self.bar.setAccessibleName("Выполнено заданий")
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        layout.addWidget(self.bar)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
        self.lesson = QWidget()
        self.pages.addWidget(self.lesson)
        layout = QVBoxLayout(self.lesson)
        layout.setContentsMargins(0, 5, 0, 0)
        layout.setSpacing(7)
        self.route = None
        self.map_button = QPushButton("Карта")
        self.map_button.setAutoDefault(True)
        self.map_button.clicked.connect(self.show_map)
        if not self.custom:
            top.insertWidget(1, self.map_button)
        self.units = QComboBox()
        self.units.addItems(list(dict.fromkeys(t.unit for t in COURSE)))
        self.tasks = QComboBox()
        selectors = QHBoxLayout()
        layout.addLayout(selectors)
        for box, name in [(self.units, "Раздел курса, Alt+1"), (self.tasks, "Задание, Alt+2")]:
            box.setAccessibleName(name)
            box.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            box.setMinimumContentsLength(8)
            selectors.addWidget(box)
        self.prompt = QPlainTextEdit()
        self.prompt.setAccessibleName("Объяснение и задание, Alt+3")
        self.prompt.setReadOnly(True)
        self.entry = Answer()
        self.entry.single = True
        self.entry.submit = self.check
        self.entry.textChanged.connect(lambda: self.save_timer.start())
        self.feedback = QPlainTextEdit()
        self.feedback.setAccessibleName("Результат проверки, Alt+5")
        self.feedback.setReadOnly(True)
        for field, stretch in [(self.prompt, 4), (self.entry, 2), (self.feedback, 2)]:
            field.setTabChangesFocus(True)
            field.setMinimumHeight(44)
            if area.height() < 520:
                field.setMaximumHeight(max(110, (area.height()-70)*2//3))
            layout.addWidget(field, stretch)
        self.grid = QGridLayout()
        self.grid.setSpacing(7)
        layout.addLayout(self.grid)
        self.actions = []
        for label, key, fn in [
            ("Проверить", "Ctrl+Return", self.check), ("Подсказка", "F3", self.hint),
            ("Читать", "F1", self.repeat), ("Ответ голосом", "F8", self.listen),
            ("Пропустить", "Ctrl+Right", self.advance), ("В редактор", "Ctrl+E", self.studio),
            ("Прогресс", "Ctrl+P", self.report), ("Повторение", "Ctrl+J", self.practice),
            ("Экзамен", "Ctrl+K", self.exam_mode), ("Назад", "Esc", self.reject)]:
            caption = {"Ctrl+Return": "Ctrl+Enter", "Ctrl+Right": "Ctrl+→"}.get(key, key)
            b = QPushButton(label, self.lesson)
            b.setAutoDefault(True)
            b.setAccessibleName(f"{label}, {caption}")
            b.setMinimumWidth(32)
            b.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            if not self.actions:
                b.setObjectName("primary")
            b.clicked.connect(fn)
            if key != "Esc":
                QShortcut(QKeySequence(key), self.lesson, activated=fn)
            self.actions.append(b)
        for i, widget in enumerate((self.units, self.tasks, self.prompt, self.entry, self.feedback), 1):
            QShortcut(QKeySequence(f"Alt+{i}"), self.lesson, activated=widget.setFocus)
        for key, fn in [("Ctrl+Shift+S", owner.speech.stop), ("Ctrl+Shift+L", self.read_feedback),
                        ("Ctrl+L", self.read_answer), ("Ctrl+=", lambda: self.scale(1)),
                        ("Ctrl++", lambda: self.scale(1)), ("Ctrl+-", lambda: self.scale(-1)),
                        ("Ctrl+0", lambda: self.scale(0)), ("Ctrl+Shift+M", self.mute)]:
            QShortcut(QKeySequence(key), self, activated=fn)
        QShortcut(QKeySequence("F6"), self.lesson, activated=self.theory)
        QShortcut(QKeySequence("Ctrl+T"), self, activated=self.show_map)
        QShortcut("Ctrl+U", self, activated=self.start_practice)
        self.scale(None)
        self.units.activated.connect(self.section)
        self.tasks.activated.connect(self.select)
        task = self.progress.recommend()
        last = BY_KEY.get(owner.preferences.value("course/last", "", type=str))
        if last and not self.progress.state(last)[4]:
            task = last
        if mode == "type":
            task = next((t for t in COURSE if t.kind == "type" and not self.progress.state(t)[4]), next(t for t in COURSE if t.kind == "type"))
        if self.custom:
            task = mode
            self.units.addItem(task.unit)
            self.heading.setText("Задание класса")
            for widget in [self.units, self.tasks, self.bar, self.points, *(self.actions[i] for i in (4, 6, 7, 8))]:
                widget.hide()
        if self.collection:
            self.tasks.show()
            self.actions[4].show()
            self.heading.setText(task.unit[:28])
            for item in self.collection:
                if owner.preferences.contains("answers/"+item.key):
                    self.drafts[item.key] = owner.preferences.value("answers/"+item.key, "", type=str)
        if self.smart:
            self.setWindowTitle("Nesty · Умная практика")
            for widget in (self.units, self.tasks, self.actions[7], self.actions[8]):
                widget.hide()
            task = self.smart.draw()
        self.last_instruction = None
        self.jump(task)
        self.rearrange()
        if mode == "report":
            QTimer.singleShot(0, self.report)

    def start_practice(self):
        if self.route and self.route.isVisible() and not self.route.phone:
            self.next_mode = "smart"
            self.accept()

    def reject(self):
        if self.smart and not self.worker:
            self.show_map()
            return
        if self.course_button.isChecked():
            self.course_button.setChecked(False)
            return
        if self.route and self.lesson.isVisible() and not self.exam and not self.worker:
            self.show_map()
            return
        if self.route and self.route.isVisible() and self.route.block and not self.route.phone:
            self.route.show_blocks()
            return
        super().reject()

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r = min(30, self.width() * 0.055)
            bg = QRadialGradient(
                self.width() * 0.5, self.height() * 0.4, max(self.width(), self.height()) * 0.6
            )
            bg.setColorAt(0, QColor("#203f54"))
            bg.setColorAt(0.62, QColor("#142237"))
            bg.setColorAt(1, QColor("#0e1625"))
            p.setBrush(bg if self.owner.theme == "dark" else QColor(self.owner.bg))
            p.setPen(QPen(QColor("#34455c"), 1))
            p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), r, r)

    def fit(self):
        area = self.screen().availableGeometry()
        center = self.geometry().center() if self.isVisible() else self.owner.geometry().center()
        if self.pages.currentWidget() == self.route:
            side = max(460, self.owner.width())
            self.resize(min(side, area.width() - 20), min(max(side, 610), area.height() - 48))
        else:
            self.resize(min(980, area.width() - 20), min(760, area.height() - 48))
        self.move(
            max(area.x(), min(area.right() + 1 - self.width(), center.x() - self.width() // 2)),
            max(area.y(), min(area.bottom() + 1 - self.height(), center.y() - self.height() // 2)),
        )

    def show_map(self):
        if self.smart and not self.worker:
            self.next_mode = "continue"
            self.accept()
            return
        if self.custom or self.exam or self.worker:
            return
        self.persist()
        self.owner.speech.stop()
        if self.route is None:
            self.route = Route(self)
            self.pages.addWidget(self.route)
        self.heading.setText("Nesty Academy")
        self.map_button.hide()
        self.course_button.show()
        self.pages.setCurrentWidget(self.route)
        self.setWindowTitle("Nesty Academy · Карта курса")
        self.route.refresh()
        self.fit()

    def open_task(self, task):
        self.owner.speech.stop()
        self.pages.setCurrentWidget(self.lesson)
        self.setWindowTitle("Nesty Academy · Задание")
        self.course_button.setChecked(False)
        self.course_button.hide()
        self.map_button.show()
        self.fit()
        self.update_stats()
        self.heading.setText(f"Задание {self.group.index(task)+1} из {len(self.group)}" if task in self.group else "Практика")
        if task != self.task or self.passed:
            self.jump(task)
        else:
            self.entry.setFocus()
            self.announce()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.rearrange()

    def rearrange(self):
        columns = max(1, min(5, int((self.width()-40) // (215*self.owner.factor))))
        for idx in range(5):
            self.grid.setColumnMinimumWidth(idx, round(192*self.owner.factor) if idx < columns else 0)
        visible = [b for b in self.actions if not b.isHidden()]
        if columns != getattr(self, "columns", 0) or visible != getattr(self, "visible_actions", []):
            self.visible_actions = visible
            self.columns = columns
            for b in self.actions:
                self.grid.removeWidget(b)
            if self.practice_finished:
                self.grid.addWidget(self.actions[0], 0, 0, 1, columns)
                return
            for i, b in enumerate(visible):
                self.grid.addWidget(b, i // columns, i % columns)

    def scale(self, delta):
        if delta is not None:
            self.owner.zoom(delta)
        size = self.owner.text_size()
        for field in (self.prompt, self.feedback, self.entry):
            field.setMinimumHeight(max(44, int(size*1.5)+18))
            font = "" if field is self.entry else 'font-family:"Segoe UI", "DejaVu Sans";'
            field.setStyleSheet(f"{font} font-size:{size}px; padding:10px; {self.owner.field_colors()} selection-background-color:#275ca1;")
        for field in (self.units, self.tasks):
            field.setStyleSheet(f"font-size:{min(24, size)}px;")

    def mute(self):
        self.owner.toggle_silence()
        self.feedback.setPlainText("Встроенная речь выключена" if self.owner.silent.isChecked() else "Встроенная речь включена")

    def section(self):
        self.jump(next(t for t in COURSE if t.unit == self.units.currentText()))

    def select(self, index):
        if index >= 0:
            self.jump(self.group[index])

    def persist(self):
        self.save_timer.stop()
        if self.exam or (self.custom and not self.collection) or not self.task:
            return
        prefs = self.owner.preferences
        key = self.task.key
        if not self.passed and (self.entry.document().isModified() or self.entry.toPlainText() != (self.task.source if self.task.kind == "program" else "")):
            prefs.setValue("answers/"+key, self.entry.toPlainText()[:50000])
        if key in self.assisted:
            prefs.setValue("assisted/"+key, True)
        prefs.sync()

    def theory(self):
        if not self.exam and not self.practice_finished:
            self.notify(self.task.lesson)

    def jump(self, task):
        self.persist()
        self.cancel()
        if self.task and not self.passed:
            self.drafts[self.task.key] = self.entry.toPlainText()
        self.task = task
        if not self.exam and not self.custom and not self.smart:
            self.owner.preferences.setValue("course/last", task.key)
        self.passed = False
        self.hints = 0
        self.group = (self.collection or [task]) if self.custom else self.exam or [t for t in COURSE if t.unit == task.unit]
        self.units.blockSignals(True)
        self.units.setCurrentText(task.unit)
        self.units.blockSignals(False)
        self.tasks.blockSignals(True)
        self.tasks.clear()
        for i, item in enumerate(self.group, 1):
            done = " · выполнено" if not self.exam and self.progress.state(item)[4] else ""
            self.tasks.addItem(f"{i}. {item.topic}{done}")
        self.tasks.setCurrentIndex(self.group.index(task))
        self.tasks.blockSignals(False)
        self.update_stats()
        if self.smart:
            self.heading.setText(f"Практика · {len(self.smart.seen)}/{LIMIT}")
        elif not self.custom and not self.exam and self.pages.currentWidget() == self.lesson:
            self.heading.setText(f"Задание {self.group.index(task)+1} из {len(self.group)}")
        program = task.kind == "program"
        self.entry.single = not program
        self.entry.setReadOnly(False)
        self.entry.setPlainText(self.drafts.get(task.key, task.source if program else ""))
        self.entry.document().setModified(False)
        self.entry.setAccessibleName("Исправьте код, Ctrl+Enter проверить" if program else "Ответ, Enter проверить")
        self.entry.setPlaceholderText("Ваш ответ" if not program else "Введите программу")
        instruction = "Переменная x уже задана. Исправьте код." if program else ""
        if self.exam and task.kind == "short":
            instruction = "Короткий ответ. Для логических операций 1 означает истину, 0 – ложь."
        surface = "#000000" if self.owner.contrast.isChecked() or self.owner.theme == "dark" else self.owner.bg
        title, note, question, code = course_colors(surface)
        if self.owner.contrast.isChecked():
            title = note = code = question
        self.prompt.clear()
        cursor = self.prompt.textCursor()
        for value, color, bold in (
            (task.topic, title, True),
            (instruction if self.exam else task.lesson, note, False),
            (task.question, question, True),
            (task.source if not program else "", code, False),
        ):
            if value:
                style = QTextCharFormat()
                style.setForeground(QColor(color))
                style.setFontWeight(QFont.Weight.Bold if bold else QFont.Weight.Normal)
                cursor.insertText(("\n\n" if cursor.position() else "") + value, style)
        cursor.setPosition(0)
        self.prompt.setTextCursor(cursor)
        self.entry.setAccessibleDescription(task.question if task.kind not in ("predict", "type") else task.source)
        self.feedback.setAccessibleDescription("")
        self.feedback.clear()
        if not self.custom:
            self.actions[4].setVisible(not self.exam)
        self.actions[0].setText("Проверить")
        self.actions[0].setAccessibleName("Проверить, Ctrl+Enter")
        self.actions[1].setEnabled(not self.exam)
        self.actions[3].setEnabled(task.kind in ("short", "predict"))
        can_edit = bool(task.source) and not task.python and task.kind != "type" and not self.exam
        self.actions[5].setEnabled(can_edit)
        self.actions[5].setVisible(can_edit)
        self.rearrange()
        self.entry.setFocus()
        QTimer.singleShot(0, self, lambda: self.announce() if self.task is task else None)

    def update_stats(self):
        if self.smart:
            self.bar.setRange(0, LIMIT)
            self.bar.setValue(len(self.smart.results))
            self.points.setText(LABELS[self.smart.action])
            return
        done = sum(bool(r[4]) for r in self.progress.records.values())
        self.bar.setRange(0, len(COURSE))
        self.bar.setValue(done)
        self.points.setText(f"{done} / {len(COURSE)}   ·   {done * 10} очков")

    def announce(self):
        if self.lesson.isVisible() and self.owner.narrate.isChecked():
            task = self.task
            if self.custom or self.exam:
                self.repeat()
                return
            text = task.question
            if task.kind in ("predict", "type") and self.last_instruction == task.question:
                text = ""
            self.last_instruction = task.question
            if task.source and task.kind != "program":
                text += "\n" + task.source
            if self.smart:
                text = f"{self.heading.text()}. {self.points.text()}. {task.unit}. " + text
            self.read_task(text)

    def repeat(self):
        if self.exam_finished or self.practice_finished:
            self.read_feedback()
            return
        self.read_task(self.prompt.toPlainText())

    def read_task(self, text):
        if self.task.kind == "program":
            text += "\n" + narrate_source(self.entry.toPlainText())
        elif self.task.kind == "predict":
            text = text.removesuffix(self.task.source) + narrate_source(self.task.source)
        if self.task.kind == "type":
            text = text.rsplit("\n", 1)[0] + " ".join(
                {" ": "пробел", ";": "точка с запятой", "(": "открыть скобку", ")": "закрыть скобку",
                 "=": "равно", "+": "плюс"}.get(c, c) + ". " for c in self.task.source)
        self.owner.say(spoken_code(text.strip()))

    def read_feedback(self):
        self.owner.say(spoken_code(self.feedback.toPlainText()))

    def read_answer(self):
        self.owner.say(spoken_code(self.entry.toPlainText()) or "Поле ответа пусто")

    def notify(self, message, brief=None):
        self.feedback.setPlainText(message)
        self.feedback.setAccessibleDescription(message)
        self.feedback.setFocus()
        if self.owner.narrate.isChecked():
            if brief:
                self.owner.say(brief)
            else:
                self.read_feedback()

    def check(self):
        if self.practice_finished:
            self.show_map()
            return
        if self.worker or self.exam_finished:
            return
        if self.passed:
            self.advance()
            return
        text = self.entry.toPlainText()
        if not text.strip():
            self.notify("Введите ответ.")
            return
        if self.task.kind in ("program", "type"):
            correct, why = self.task.assess(text)
        else:
            verdict = judge(text, self.task.solution, self.task.hint, self.task.key)
            if verdict.clarify:
                self.notify(verdict.message)
                return
            correct, why = verdict.correct, verdict.message
        if self.exam:
            self.answers.append((self.task, correct))
            self.passed = True
            if len(self.answers) == len(self.exam):
                self.finish_exam()
            else:
                self.jump(self.exam[len(self.answers)])
            return
        if self.custom:
            from nesty.academy.courses import note
            note(self.owner.preferences, self.task, correct, why)
            self.notify(("Верно! " if correct else "") + why)
            return
        first = not self.progress.state(self.task)[4]
        helped = self.task.key in self.assisted
        self.progress.record(self.task, correct, helped)
        if self.smart:
            self.smart.answer(correct and not helped)
        self.update_stats()
        if correct:
            self.passed = True
            self.entry.setReadOnly(True)
            self.actions[1].setEnabled(False)
            self.actions[3].setEnabled(False)
            self.drafts.pop(self.task.key, None)
            self.owner.preferences.remove("answers/"+self.task.key)
            self.owner.preferences.remove("assisted/"+self.task.key)
            self.assisted.discard(self.task.key)
            self.tasks.setItemText(self.tasks.currentIndex(), f"{self.tasks.currentIndex()+1}. {self.task.topic} · выполнено")
            self.owner.preferences.sync()
            self.actions[4].hide()
            self.rearrange()
            self.actions[0].setText("Далее")
            self.actions[0].setAccessibleName(self.actions[0].text() + ", Ctrl+Enter")
            self.notify("Верно! " + ("Получено 10 очков. " if first else "Повторение пройдено. ") +
                        why + " " + explanation(self.task), brief="Верно!")
        else:
            self.assisted.add(self.task.key)
            self.notify(why or "Попробуйте ещё раз.")
            if self.entry.single:
                self.entry.selectAll()

    def advance(self):
        if self.smart and not self.worker:
            if self.practice_finished:
                self.show_map()
                return
            self.smart.skip()
            if len(self.smart.seen) < LIMIT:
                self.jump(self.smart.draw())
                return
            self.persist()
            self.practice_finished = True
            self.passed = True
            self.update_stats()
            self.heading.setText("Итоги практики")
            self.points.clear()
            for widget in (self.entry, self.prompt, self.map_button, *self.actions[1:]):
                widget.hide()
            self.actions[0].setText("К карте")
            self.actions[0].setAccessibleName("К карте, Ctrl+Enter")
            self.rearrange()
            self.notify(self.smart.summary())
            self.actions[0].setFocus()
            return
        if self.collection and not self.worker:
            index = self.collection.index(self.task)
            if index + 1 == len(self.collection):
                self.notify("Конец сборника. Для повтора выберите урок в списке.")
            else:
                self.jump(self.collection[index+1])
            return
        if self.custom or self.exam or self.worker:
            return
        index = COURSE.index(self.task)
        if index + 1 == len(COURSE):
            self.report()
        else:
            self.jump(COURSE[index + 1])

    def hint(self):
        if self.exam or self.passed:
            return
        self.hints += 1
        self.assisted.add(self.task.key)
        if self.custom:
            hints = self.task.hints if self.task.hints is not None else (self.task.hint,)
            self.notify(hints[self.hints-1] if self.hints <= len(hints) else "Подсказок больше нет.")
        elif self.hints == 1:
            self.notify(self.task.hint + " Alt+4 – к ответу. Ещё раз F3 – пример решения.")
        else:
            self.notify("Пример решения.\n" + self.task.solution.split("|")[0])

    def report(self):
        if not self.exam and not self.custom and not self.practice_finished:
            score = self.owner.preferences.value("exam/score", -1, type=int)
            self.notify(self.progress.summary() + (f"\nСамопроверка – {score} из 7." if score >= 0 else ""))

    def practice(self):
        if not self.smart and not self.exam and not self.custom:
            self.jump(self.progress.recommend())

    def exam_mode(self):
        if self.worker or self.custom or self.smart:
            return
        if self.exam:
            if not self.exam_finished and QMessageBox.question(
                    self, "Выйти из экзамена?", "Незавершённые ответы не сохранятся.") != QMessageBox.StandardButton.Yes:
                return
            self.exam.clear()
            self.exam_finished = False
            self.drafts = self.saved_drafts
            self.passed = True
            self.jump(self.before_exam)
        else:
            if not self.passed:
                self.drafts[self.task.key] = self.entry.toPlainText()
            self.persist()
            self.before_exam = self.task
            self.saved_drafts, self.drafts = self.drafts, {}
            self.exam = [random.choice([t for t in COURSE if t.unit == u])
                         for u in random.sample(list(dict.fromkeys(t.unit for t in COURSE)), 7)]
            self.answers = []
            self.passed = True
            self.jump(self.exam[0])
        for w in [self.units, self.tasks, *(self.actions[i] for i in (1, 4, 6, 7))]:
            w.setEnabled(not self.exam)
        self.actions[8].setText("К курсу" if self.exam else "Экзамен")
        self.actions[8].setAccessibleName(self.actions[8].text())
        self.map_button.setEnabled(not self.exam)
        self.heading.setText("Самопроверка" if self.exam else "NESTY   /   Практика")

    def finish_exam(self):
        missed = [t.topic for t, ok in self.answers if not ok]
        score = len(self.exam) - len(missed)
        self.exam_finished = True
        self.entry.setReadOnly(True)
        self.owner.preferences.setValue("exam/score", score)
        self.notify(f"Результат – {score} из {len(self.exam)}. " +
                    ("Повторите темы. " + ", ".join(missed) if missed else "Все ответы верны!") +
                    " Ctrl+K – к курсу.")

    def studio(self):
        if self.practice_finished or self.exam or not self.actions[5].isEnabled():
            return
        source = self.task.source
        if self.task.kind == "program":
            source = f"x = {self.task.cases[0][0]}\n" + self.entry.toPlainText()
        if self.owner.confirm_changes():
            self.accept()
            self.owner.load_program(None, source)
            self.owner.editor.document().setModified(True)

    def listen(self):
        if self.owner.listener:
            self.owner.cancel_voice()
            return
        if self.worker:
            self.cancel()
            return
        if self.exam_finished or self.passed or not self.actions[3].isEnabled():
            return
        self.owner.speech.stop()
        self.cancelled = False
        self.worker = Listener(self)
        self.worker.mode = "captions"
        self.worker.single_caption = True
        self.worker.listening.connect(self.ready)
        self.worker.caption.connect(self.heard)
        self.worker.finished.connect(self.stopped)
        self.feedback.setPlainText("Подготовка микрофона. F8 – отменить.")
        self.worker.start()

    def ready(self):
        if not self.cancelled:
            self.feedback.setPlainText("Слушаю ответ. F8 – отменить.")
            QApplication.beep()

    def heard(self, text, final):
        if final and text and not self.cancelled:
            self.entry.setPlainText(text)
            self.entry.setFocus()
            self.feedback.setPlainText("Проверьте ответ. Enter – подтвердить.")
            if self.owner.narrate.isChecked():
                self.read_answer()
            self.cancelled = True

    def stopped(self):
        QApplication.beep()
        worker, self.worker = self.worker, None
        worker.deleteLater()
        if not self.cancelled:
            self.notify("Ответ не распознан. " + worker.message + ". Alt+4 – ввести с клавиатуры.")

    def cancel(self):
        if self.worker:
            self.cancelled = True
            self.worker.requestInterruption()
            self.feedback.setPlainText("Микрофон выключается.")

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.cancel()

    def done(self, result):
        self.persist()
        self.cancel()
        if self.worker:
            self.owner.cancel_background(self.worker)
        self.save_timer.stop()
        self.owner.speech.stop()
        super().done(result)
