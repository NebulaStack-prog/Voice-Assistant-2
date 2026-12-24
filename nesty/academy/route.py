"""Two levels of native buttons with a single ordered path per page."""

import random
from PySide6.QtCore import Qt, QSize, QPointF, QRectF, QTimer, QEvent
from PySide6.QtGui import QIcon, QPixmap, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup, QToolButton,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
    QSizePolicy,
)

from nesty.academy.curriculum import CATALOG
from nesty.academy.mission import Mission, STAGES, completed
from nesty.ui.access import run_window
from nesty.academy.sky import scene, MINT

K = Qt.Key
CENTER = Qt.AlignmentFlag.AlignCenter
UNITS = tuple(dict.fromkeys(t.unit for t in CATALOG))
GROUPS = tuple(tuple(t for t in CATALOG if t.unit == name) for name in UNITS)


class Stop(QPushButton):
    def __init__(self, path, i):
        super().__init__(str(i + 1), path)
        self.path, self.i = path, i
        route = path.route
        self.setAutoDefault(False)
        side = round((72 if path.block else 82) * path.zoom)
        self.setFixedSize(side, side)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if route.phone:
            self.done = completed(route.owner.preferences, i)
            self.caption = STAGES[i].title
            state = "Выполнено" if self.done else "Открыть"
            name = f"Урок {i+1} из {len(STAGES)}. {self.caption}. {state}"
            self.clicked.connect(lambda: route.open_phone(i))
        elif path.block:
            task = route.group[i]
            self.done = route.completed(task)
            self.practice = task.kind == "program"
            state = "Выполнено" if self.done else "Практикум" if self.practice else "Открыть"
            name = f"{task.unit}. Задание {i+1} из {len(route.group)}. {task.topic}. {state}"
            self.setAccessibleDescription(task.question)
            self.caption = task.topic
            self.clicked.connect(lambda: route.study.open_task(task))
        else:
            group = GROUPS[i]
            solved = sum(map(route.completed, group))
            self.done = solved == len(group)
            name = f"Блок {UNITS[i]}. Выполнено {solved} из {len(group)}"
            self.caption = UNITS[i].split(" · ")[-1]
            self.clicked.connect(lambda: route.show_tasks(i))
        self.setAccessibleName(name)
        self.setToolTip(name)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        route = self.path.route
        route.scroll.ensureWidgetVisible(self, 0, 6)
        route.select(self)
        if route.owner.narrate.isChecked():
            route.owner.say(self.accessibleName())

    def enterEvent(self, event):
        super().enterEvent(event)
        self.path.route.caption.setText(self.caption)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.path.route.caption.setText(self.path.route.selected_caption)
        self.update()

    def keyPressEvent(self, event):
        if event.modifiers() != Qt.KeyboardModifier.NoModifier:
            return super().keyPressEvent(event)
        key = event.key()
        if key in (K.Key_Return, K.Key_Enter):
            self.click()
            return
        nodes = self.path.nodes
        target = {
            K.Key_Home: 0,
            K.Key_End: len(nodes) - 1,
            K.Key_Left: self.i - 1,
            K.Key_Up: self.i - 1,
            K.Key_Right: self.i + 1,
            K.Key_Down: self.i + 1,
        }
        if key in target:
            nodes[max(0, min(len(nodes) - 1, target[key]))].setFocus()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(self.path.zoom, self.path.zoom)
        r = 23 if self.path.block else 28
        p.translate(r + 13, r + 10)
        face, base = (MINT, "#209686") if self.done else ("#bdbdbd", "#737373")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#0c0b21"))
        p.drawEllipse(QPointF(0, 10), r, r)
        p.setBrush(QColor(base))
        p.drawEllipse(QPointF(0, 7), r, r)
        owner = self.path.route.owner
        focused = self.hasFocus() and self.property("keyboardFocus") is not False
        if focused or self.i == self.path.route.index:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(owner.focus_color if focused else owner.fg), 3 if focused else 2))
            p.drawEllipse(QPointF(0, 3), r + 8, r + 8)
        p.translate(0, 5 if self.isDown() else -2 if self.underMouse() else 0)
        p.setPen(Qt.PenStyle.NoPen)
        g = QLinearGradient(-r, -r, r * 0.4, r)
        g.setColorAt(0, QColor(face).lighter(123))
        g.setColorAt(0.65, QColor(face))
        p.setBrush(g)
        p.drawEllipse(QPointF(), r, r)
        p.setBrush(QColor(255, 255, 255, 155))
        p.save()
        p.rotate(-35)
        p.drawEllipse(QPointF(0, -r * 0.77), r * 0.22, r * 0.065)
        p.restore()
        p.setPen(QColor("#10232c"))
        font = QFont("Segoe UI")
        font.setPixelSize(round(r * 0.73))
        font.setWeight(QFont.Weight.ExtraBold)
        p.setFont(font)
        p.drawText(QRectF(-r, -r, r * 2, r * 2), CENTER, self.text())
        if self.done:
            p.translate(0.77 * r, 0.72 * r)
            p.setBrush(QColor("#192b45"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(), 12, 12)
            p.setPen(QPen(QColor(MINT), 2.5))
            p.drawLine(-6, 0, -2, 4)
            p.drawLine(-2, 4, 6, -5)


class Path(QWidget):
    def __init__(self, route, block):
        super().__init__()
        self.route, self.block = route, block
        self.zoom = route.owner.factor
        self.step = round((78 if block else 90) * self.zoom)
        count = len(route.group if block else UNITS)
        self.nodes = [Stop(self, i) for i in range(count)]
        self.setFixedHeight(self.step * count + 24)
        self.setMinimumWidth(self.nodes[0].width() + 4)
        self.setAutoFillBackground(False)

    def resizeEvent(self, event):
        spread = max(
            0, min(128 * self.zoom, self.width() * 0.26, (self.width() - self.nodes[0].width()) / 2 - 3)
        )
        for i, button in enumerate(self.nodes):
            x = self.width() / 2 + spread * (0, -0.78, -1, -0.38, 0.55, 1, 0.65, -0.25)[i % 8]
            button.move(
                round(x - button.width() / 2), 12 + self.step * i + (self.step - button.height()) // 2
            )

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = event.rect()
        dark = QColor(self.route.owner.bg).lightness() < 130
        star = (160, 218, 237) if dark else (43, 87, 136)
        for y in range(area.top() // 500 * 500, area.bottom() + 1, 500):
            rng = random.Random(y + 75)
            for _ in range(72):
                p.setPen(
                    QPen(QColor(*star, rng.randrange(50, 175)), rng.choice([1, 1.5, 2]))
                )
                p.drawPoint(rng.randrange(self.width()), y + rng.randrange(500))
            for _ in range(4):
                x, cy = rng.randrange(self.width()), y + rng.randrange(500)
                p.setPen(QPen(QColor(*star), 1.4))
                p.drawLine(x - 3, cy, x + 3, cy)
                p.drawLine(x, cy - 4, x, cy + 4)
        for a, b in zip(self.nodes, self.nodes[1:]):
            start, end = [QPointF(n.geometry().center()) for n in (a, b)]
            mid = (start.y() + end.y()) / 2
            line = QPainterPath(start)
            line.cubicTo(start.x(), mid, end.x(), mid, end.x(), end.y())
            color = (MINT if dark else "#08776e") if a.done else ("#99a5b5" if dark else "#59667a")
            pen = QPen(QColor(color), 4 * self.zoom)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            if not self.block:
                pen.setDashPattern([1.3, 2.8])
            p.setPen(pen)
            p.drawPath(line)
        for j, i in enumerate(range(1, len(self.nodes), 4)):
            x = self.width() / 2 + (1 if j % 2 == 0 else -1) * min(144, self.width() * 0.29)
            scene(
                p,
                (j * (1 + self.block // 7) + self.block) % 7,
                x,
                12 + self.step * (i + 0.62),
                min(1, self.width() / 420, max(0, (self.width()-self.nodes[0].width()) / 230)),
            )


def course_icon(phone):
    pix = QPixmap(288, 208)
    pix.fill(Qt.GlobalColor.transparent)
    with QPainter(pix) as p:
        p.scale(4, 4)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        gradient = QLinearGradient(0, 0, 72, 52)
        gradient.setColorAt(0, QColor("#9585ff" if phone else "#13d5b6"))
        gradient.setColorAt(1, QColor("#5851d4" if phone else "#008981"))
        p.setBrush(gradient)
        p.drawRoundedRect(0, 0, 72, 52, 12, 12)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("white"), 4, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        if phone:
            p.drawRoundedRect(23, 8, 24, 36, 5, 5)
            p.drawLine(32, 38, 38, 38)
            p.drawLine(32, 9, 38, 9)
        else:
            for x, dx in ((24, -10), (48, 10)):
                p.drawLine(x, 17, x+dx, 26)
                p.drawLine(x, 35, x+dx, 26)
            p.drawLine(40, 13, 32, 39)
    return QIcon(pix)


class Route(QWidget):
    def __init__(self, study):
        super().__init__()
        self.study, self.owner = study, study.owner
        self.block = 0
        self.index = 0
        self.selected_caption = ""
        self.path = None
        self.setStyleSheet(
            "QScrollArea, QScrollArea > QWidget > QWidget {background:transparent; border:0;}"
        )
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 2, 0, 2)
        box.setSpacing(4)
        self.courses = QButtonGroup(self)
        self.picker = QWidget()
        self.picker.hide()
        strip = QHBoxLayout(self.picker)
        strip.setContentsMargins(0, 2, 0, 4)
        strip.setSpacing(12)
        strip.addStretch()
        accent = "#68dcff" if self.owner.theme == "dark" else self.owner.fg
        scale = self.owner.factor
        for index, name in enumerate(("Информатика", "Сервер на телефоне")):
            tile = QToolButton()
            tile.setText(name)
            tile.setAccessibleName(name if index else "Информатика и программирование")
            tile.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            tile.setIcon(course_icon(index))
            tile.setIconSize(QSize(72, 52) * min(scale, 1.35))
            tile.setCheckable(True)
            tile.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            tile.setStyleSheet(f"""
                QToolButton {{border:2px solid transparent; border-radius:17px;
                    padding:6px; color:{self.owner.fg}; font-weight:600; background:transparent;}}
                QToolButton:hover {{background:rgba(125,170,210,35);}}
                QToolButton:checked {{border-color:{accent}; background:rgba(105,196,255,24);}}
                QToolButton[keyboardFocus=true]:focus {{border:2px dashed {self.owner.focus_color};}}
            """)
            self.courses.addButton(tile, index)
            strip.addWidget(tile)
        strip.addStretch()
        box.addWidget(self.picker)
        selected = self.owner.preferences.value("course/phoneSelected", False, type=bool)
        self.active_id = int(selected)
        self.courses.button(self.active_id).setChecked(True)
        self.courses.idClicked.connect(self.change_course)
        self.toggle = study.course_button
        self.toggle.setIconSize(QSize(44, 32) * min(scale, 1.4))
        self.toggle.setCheckable(True)
        self.toggle.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.toggle.setStyleSheet(f"""
            QToolButton {{padding:3px; border:2px solid transparent; border-radius:11px;}}
            QToolButton:hover, QToolButton:checked {{border-color:{accent};}}
            QToolButton[keyboardFocus=true]:focus {{border-color:{self.owner.focus_color};}}
        """)
        self.toggle.toggled.connect(self.toggle_picker)
        self.update_icon()
        QShortcut("Alt+0", study, activated=lambda: self.focus_course() if self.isVisible() else None)
        row = QHBoxLayout()
        self.back = QPushButton("←")
        self.back.setAutoDefault(True)
        self.back.setAccessibleName("К разделам курса, Esc")
        self.back.clicked.connect(self.show_blocks)
        row.addWidget(self.back)
        self.caption = QLabel()
        self.caption.setWordWrap(True)
        self.caption.setAlignment(CENTER)
        self.caption.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.caption.setStyleSheet(f"font-size:{round(15*self.owner.factor)}px;font-weight:600;")
        row.addWidget(self.caption, 1)
        box.addLayout(row)
        self.title = self.caption
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.scroll.viewport().setAutoFillBackground(False)
        box.addWidget(self.scroll, 1)
        self.resume = QPushButton("Продолжить   ·   Enter")
        self.resume.setAutoDefault(False)
        self.resume.setObjectName("primary")
        self.resume.setMinimumHeight(round(38 * self.owner.factor))
        self.resume.clicked.connect(self.open_selected)
        self.resume.installEventFilter(self)
        self.toggle.installEventFilter(self)
        for tile in self.courses.buttons():
            tile.installEventFilter(self)
        self.smart_button = QPushButton("Умная практика")
        self.smart_button.setAccessibleName("Умная практика, пять заданий, Ctrl+U")
        self.smart_button.setAutoDefault(False)
        self.smart_button.installEventFilter(self)
        self.smart_button.clicked.connect(self.study.start_practice)
        box.addWidget(self.resume)
        box.addWidget(self.smart_button)
        for key, fn in [
            ("Alt+1", self.show_blocks),
            ("Alt+2", self.show_selected),
            ("F1", self.repeat),
            ("Ctrl+Return", self.resume.click),
        ]:
            QShortcut(key, self, activated=fn, context=Qt.ShortcutContext.WidgetWithChildrenShortcut)

    @property
    def phone(self):
        return self.courses.checkedId() == 1

    def update_icon(self):
        active = self.courses.checkedButton()
        self.toggle.setIcon(active.icon())
        self.toggle.setAccessibleName(f"Выбрать курс, Alt+0. {active.accessibleName()}")
        self.toggle.setToolTip(active.text())

    def toggle_picker(self, visible):
        self.picker.setVisible(visible)
        if visible:
            self.courses.checkedButton().setFocus()
        else:
            self.toggle.setFocus()

    def focus_course(self):
        self.toggle.setChecked(True)
        self.courses.checkedButton().setFocus()

    def change_course(self, index):
        self.owner.speech.stop()
        self.toggle.setChecked(False)
        self.update_icon()
        if self.active_id != index:
            self.active_id = index
            self.owner.preferences.setValue("course/phoneSelected", self.phone)
            if self.phone:
                self.show_phone()
            else:
                self.show_blocks()
        self.nodes[self.index].setFocus()

    def show_phone(self, index=None):
        self.group = STAGES
        if index is None:
            index = next((i for i in range(len(STAGES)) if not completed(self.owner.preferences, i)), 0)
        self.display(1, index)

    def open_selected(self):
        if self.phone:
            self.open_phone(self.index)
        else:
            self.study.open_task(self.selection)

    def open_phone(self, index):
        self.toggle.setChecked(False)
        self.nodes[index].setFocus()
        self.owner.speech.stop()
        dialog = Mission(self.owner, index)
        dialog.setParent(self.study, dialog.windowFlags())
        run_window(dialog, self.owner)
        self.owner.speech.stop()
        target = dialog.index
        if dialog.pending and target + 1 < len(STAGES):
            target += 1
        self.show_phone(target)
        QTimer.singleShot(0, self.path, self.nodes[target].setFocus)
        dialog.deleteLater()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.FocusIn and isinstance(obj, QToolButton) and self.owner.narrate.isChecked():
            self.owner.say(obj.accessibleName())
        if obj is self.toggle and event.type() == QEvent.Type.KeyPress:
            if event.key() in (K.Key_Return, K.Key_Enter):
                self.toggle.click()
                return True
            return super().eventFilter(obj, event)
        if event.type() == QEvent.Type.KeyPress and isinstance(obj, QToolButton):
            if event.key() in (K.Key_Left, K.Key_Up, K.Key_Right, K.Key_Down):
                delta = 1 if event.key() in (K.Key_Right, K.Key_Down) else -1
                self.courses.button((self.courses.id(obj) + delta) % len(self.courses.buttons())).setFocus()
                return True
            if event.key() in (K.Key_Return, K.Key_Enter):
                obj.click()
                return True
        if event.type() == QEvent.Type.KeyPress and obj in (self.resume, self.smart_button):
            if event.key() in (K.Key_Return, K.Key_Enter):
                obj.click()
                return True
            if event.key() in (K.Key_Up, K.Key_Down):
                self.nodes[self.index].setFocus()
                return True
        return super().eventFilter(obj, event)

    def completed(self, task):
        return bool(self.study.progress.state(task)[4])

    def repeat(self):
        item = self.focusWidget() or self.resume
        self.owner.say(item.accessibleName())

    def refresh(self):
        task = self.study.task
        if self.study.passed:
            task = next(
                (t for t in CATALOG[CATALOG.index(task) + 1 :] if not self.completed(t)),
                self.study.progress.recommend(),
            )
        self.selection = task
        self.section = UNITS.index(task.unit)
        if self.phone:
            self.show_phone()
        elif self.path:
            self.show_tasks(self.section)
        else:
            self.show_blocks()
        self.resume.setFocus()
        QTimer.singleShot(0, self, self.intro)

    def intro(self):
        if self.isVisible():
            self.scroll.ensureWidgetVisible(self.nodes[self.index], 0, 6)
            if self.owner.narrate.isChecked():
                self.owner.say(
                    self.resume.accessibleName()
                )

    def show_blocks(self):
        if self.phone:
            self.focus_course()
        else:
            self.display(0, self.section)

    def show_selected(self):
        if self.phone:
            self.nodes[self.index].setFocus()
        else:
            self.show_tasks(self.section)

    def show_tasks(self, row):
        self.section = row
        self.group = GROUPS[row]
        index = self.group.index(self.selection) if self.selection in self.group else self.first(row)
        self.display(row + 1, index)

    def first(self, row):
        return next((i for i, t in enumerate(GROUPS[row]) if not self.completed(t)), 0)

    def display(self, block, index):
        self.toggle.setChecked(False)
        self.block = block
        self.smart_button.setVisible(not self.phone)
        self.back.setVisible(bool(block) and not self.phone)
        self.study.heading.setText(f"Блок {block:02}" if block and not self.phone else "Курсы")
        items = self.group if block else CATALOG
        if self.phone:
            done = sum(completed(self.owner.preferences, i) for i in range(len(STAGES)))
        else:
            done = sum(map(self.completed, items))
        self.study.bar.setRange(0, len(items))
        self.study.bar.setValue(done)
        self.study.points.setText(f"{done} / {len(items)}")
        old = self.scroll.takeWidget()
        if old:
            old.hide()
            old.deleteLater()
        self.path = Path(self, block)
        self.nodes = self.path.nodes
        self.scroll.setWidget(self.path)
        self.path.setAutoFillBackground(False)
        self.select(self.nodes[index])
        self.nodes[index].setFocus()
        QTimer.singleShot(
            0, self.path, lambda: self.scroll.ensureWidgetVisible(self.nodes[self.index], 0, 6)
        )

    def select(self, node):
        previous = self.index
        self.index = node.i
        if previous < len(self.nodes):
            self.nodes[previous].update()
        node.update()
        if self.phone:
            self.caption.setText(node.caption)
            self.selected_caption = node.caption
            self.resume.setText("Повторить урок" if node.done else "Начать урок")
            self.resume.setAccessibleName(node.accessibleName())
            return
        if self.block:
            self.selection = self.group[node.i]
        else:
            self.section = node.i
            if self.selection not in GROUPS[self.section]:
                self.selection = GROUPS[self.section][self.first(self.section)]
        self.selected_caption = node.caption
        self.caption.setText(node.caption)
        self.resume.setAccessibleName(f"Открыть задание. {self.selection.unit}. {self.selection.topic}")
        self.resume.setText("Открыть задание" if self.block else "Продолжить обучение")
