"""Keyboard-first course map. Every stop is an ordinary accessible button."""
from PySide6.QtCore import Qt, QTimer, QEvent
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QListWidget, QScrollArea, QFrame, QSizePolicy, QBoxLayout)
from nesty.academy.curriculum import CATALOG


class Stop(QPushButton):
    def __init__(self, route, index, task):
        super().__init__()
        self.route, self.index = route, index
        done = bool(route.study.progress.state(task)[4])
        current = route.target == task
        state = "Выполнено" if done else "Продолжить" if current else "Открыть"
        kind = {"program": "Практика", "predict": "Разбор кода", "type": "Печать"}.get(task.kind, "Вопрос")
        caption = task.question.splitlines()[0] if task.kind == "short" else task.topic
        if task.key == "io-0":
            caption = "Как компьютер использует микрофон?"
        if task.key == "io-2":
            caption = "Как прочитать текст на ощупь?"
        self.setAccessibleName(f"{task.unit}. Задание {index+1} из {len(route.group)}. "
                               f"{caption}. {kind}. {state}.")
        self.setAccessibleDescription(task.question)
        self.setAutoDefault(False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(lambda: route.study.open_task(task))
        self.setObjectName("stop")
        size = route.px
        diameter = size(42)
        self.setMinimumHeight(size(82))
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        row = QHBoxLayout(self)
        row.setContentsMargins(size(10), size(7), size(10), size(7))
        row.setSpacing(size(14))
        circle = QLabel("✓" if done else str(index + 1))
        circle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        circle.setFixedSize(diameter, diameter)
        circle.setStyleSheet(f"border-radius:{diameter//2}px; border:2px solid {route.tint};"
                             f"background:{route.tint if current or done else route.panel};"
                             f"color:{route.ink if current or done else route.tint};"
                             f"font-size:{size(17)}px; font-weight:bold;")
        row.addWidget(circle)
        lines = QVBoxLayout()
        lines.setSpacing(2)
        for text, color, weight, font in [(caption, route.owner.fg, 700, 16),
                                          (task.topic + "   ·   " + state if task.kind == "short" else kind + "   ·   " + state, route.tint, 500, 13)]:
            label = QLabel(text)
            label.setWordWrap(True)
            label.setStyleSheet(f"color:{color}; font-size:{size(font)}px; font-weight:{weight};")
            lines.addWidget(label)
        row.addLayout(lines, 1)
        if current:
            self.setProperty("current", True)
        for label in self.findChildren(QLabel):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.route.scroll.ensureWidgetVisible(self, 0, 8)
        if self.route.owner.narrate.isChecked():
            self.route.owner.say(self.accessibleName())

    def keyPressEvent(self, event):
        key = event.key()
        if event.modifiers() == Qt.KeyboardModifier.NoModifier:
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.click()
                return
            if key in (Qt.Key.Key_Left, Qt.Key.Key_Up, Qt.Key.Key_Right, Qt.Key.Key_Down,
                       Qt.Key.Key_Home, Qt.Key.Key_End):
                i = self.index + (-1 if key in (Qt.Key.Key_Left, Qt.Key.Key_Up) else 1)
                if key == Qt.Key.Key_Home:
                    i = 0
                if key == Qt.Key.Key_End:
                    i = len(self.route.nodes)-1
                self.route.nodes[max(0, min(i, len(self.route.nodes)-1))].setFocus()
                return
        super().keyPressEvent(event)


class Route(QWidget):
    def __init__(self, study):
        super().__init__()
        self.study, self.owner = study, study.owner
        self.units = list(dict.fromkeys(t.unit for t in CATALOG))
        self.nodes = []
        self.target = None
        self.tint, self.panel, self.ink = {
            "dark": ("#77ead9", "#1b304a", "#09212b"),
            "light": ("#04665f", "#e7f1f8", "#ffffff")
        }.get(self.owner.theme, (self.owner.fg, self.owner.bg, self.owner.bg))
        self.px = lambda n: round(n*self.owner.factor)
        self.setStyleSheet(f"""
            QListWidget {{background:{self.panel}; border:2px solid transparent; border-radius:14px;
                padding:4px; outline:0; font-size:{self.px(14)}px;}}
            QListWidget::item {{padding:10px 6px; border-radius:8px;}}
            QListWidget::item:selected {{background:{self.tint};color:{self.ink};}}
            QPushButton#stop {{background:{self.panel};border:2px solid transparent; padding:0;}}
            QPushButton#stop[current=true], QPushButton#stop:hover {{border-color:{self.tint};}}
            QPushButton#stop:focus, QListWidget:focus {{border:2px solid {self.owner.focus_color};}}
            QScrollArea {{border:none;}}
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(12)
        self.title = QLabel()
        self.title.setWordWrap(True)
        self.title.setStyleSheet(f"font-size:{min(42, self.px(24))}px; font-weight:700;")
        root.addWidget(self.title)
        self.resume = QPushButton("Продолжить обучение")
        self.resume.setAutoDefault(False)
        self.resume.installEventFilter(self)
        self.resume.setObjectName("resume")
        self.resume.setStyleSheet(f"""
            QPushButton#resume {{background:{self.tint};color:{self.ink};border:3px solid {self.tint};}}
            QPushButton#resume:focus {{border:3px solid {self.ink};}}
        """)
        self.resume.setMinimumHeight(self.px(42))
        self.resume.clicked.connect(lambda: study.open_task(self.selection))
        root.addWidget(self.resume)
        self.body = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.body.setSpacing(16)
        root.addLayout(self.body, 1)
        self.sections = QListWidget()
        self.sections.setWordWrap(True)
        self.sections.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sections.setAccessibleName("Разделы курса. Стрелки для выбора, Enter для перехода к заданиям")
        self.sections.addItems(self.units)
        self.sections.currentRowChanged.connect(self.render)
        self.sections.itemActivated.connect(lambda *_: self.focus_node())
        self.body.addWidget(self.sections, 2)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.body.addWidget(self.scroll, 3)
        tip = QLabel("Разделы   Alt+1     •     Задания   Alt+2     •     Открыть   Enter     •     Выйти   Esc")
        tip.setWordWrap(True)
        root.addWidget(tip)
        for key, fn in [("Alt+1", self.sections.setFocus), ("Alt+2", self.focus_node),
                        ("F1", self.repeat), ("Ctrl+Return", self.resume.click)]:
            QShortcut(QKeySequence(key), self, activated=fn,
                      context=Qt.ShortcutContext.WidgetWithChildrenShortcut)

    def eventFilter(self, obj, event):
        if (obj is self.resume and event.type() == QEvent.Type.KeyPress
                and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)):
            self.resume.click()
            return True
        return super().eventFilter(obj, event)

    def repeat(self):
        item = self.focusWidget()
        self.owner.say(item.accessibleName() if isinstance(item, Stop) else self.resume.accessibleName())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.body.setDirection(QBoxLayout.Direction.TopToBottom if self.width() < self.px(620)
                               else QBoxLayout.Direction.LeftToRight)

    def refresh(self):
        t = self.study.task
        if self.study.passed:
            t = next((x for x in CATALOG[CATALOG.index(t)+1:] if not self.study.progress.state(x)[4]),
                     self.study.progress.recommend())
        self.target = t
        self.sections.blockSignals(True)
        self.sections.setCurrentRow(self.units.index(t.unit))
        self.sections.blockSignals(False)
        self.render(self.sections.currentRow())
        name = f"Продолжить   ·   {t.unit.split(' · ')[-1]}   /   {t.topic}"
        self.resume.setAccessibleName(name)
        self.resume.setToolTip(name)
        self.resume.setText("Продолжить   ·   Enter")
        self.resume.setFocus()
        QTimer.singleShot(0, self, self.intro)

    def intro(self):
        if self.isVisible():
            self.sections.scrollToItem(self.sections.currentItem())
            self.scroll.ensureWidgetVisible(self.nodes[self.start], 0, 5)
            if self.owner.narrate.isChecked():
                self.owner.say("Карта курса. " + self.resume.accessibleName() +
                               ". Enter – продолжить. Альт один – выбрать раздел. Альт два – задания.")

    def focus_node(self):
        self.nodes[self.start].setFocus()

    def render(self, row):
        if row < 0:
            return
        unit = self.units[row]
        self.group = [t for t in CATALOG if t.unit == unit]
        done = sum(bool(self.study.progress.state(t)[4]) for t in self.group)
        title = unit if self.owner.factor < 1.5 else f"Раздел {row+1}"
        self.title.setText(f"{title}   ·   {done} из {len(self.group)}")
        next_task = self.target if unit == self.target.unit else next(
            (task for task in self.group if not self.study.progress.state(task)[4]), self.group[0])
        self.resume.setText("Продолжить   ·   Enter" if next_task == self.target else "Начать раздел   ·   Enter")
        self.resume.setAccessibleName(f"{self.resume.text()}. {unit}. {next_task.topic}")
        self.resume.setToolTip(self.resume.accessibleName())
        self.selection = next_task
        self.start = self.group.index(self.target) if self.target in self.group else next(
            (i for i,t in enumerate(self.group) if not self.study.progress.state(t)[4]), 0)
        page = QWidget()
        path = QVBoxLayout(page)
        path.setContentsMargins(2, 1, 8, 1)
        path.setSpacing(0)
        self.nodes = []
        for i, t in enumerate(self.group):
            if i:
                line = QFrame()
                line.setFixedSize(3, self.px(12))
                line.setStyleSheet(f"background:{self.tint};")
                connector = QHBoxLayout()
                connector.addSpacing(self.px(30))
                connector.addWidget(line)
                connector.addStretch()
                path.addLayout(connector)
            node = Stop(self, i, t)
            path.addWidget(node)
            self.nodes.append(node)
        path.addStretch()
        self.scroll.setWidget(page)
        self.scroll.verticalScrollBar().setValue(0)
        if self.sections.hasFocus() and self.owner.narrate.isChecked():
            self.owner.say(self.title.text())
