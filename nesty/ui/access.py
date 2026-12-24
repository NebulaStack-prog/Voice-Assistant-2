"""Common keyboard layer and display preferences for Nesty windows."""
from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QKeySequence, QColor, QPainter, QPainterPath, QRegion
from PySide6.QtWidgets import (QApplication, QWidget, QPushButton, QCheckBox, QComboBox,
                               QLineEdit, QPlainTextEdit, QDialog, QColorDialog, QVBoxLayout,
                               QLabel, QMenu, QScrollArea, QSlider, QMessageBox, QListWidget)

def luminance(color):
    def linear(x):
        return x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4
    return sum(k*linear(x) for k, x in zip((.2126, .7152, .0722), color.getRgbF()))


def course_colors(background):
    """Choose readable title, explanation, question and code colors against the actual surface."""
    level = luminance(QColor(background))
    ink = "#ffffff" if level <= .183 else "#101010" if level >= .2 else "#000000"
    def readable(light, dark):
        for color in (light, dark):
            low, high = sorted((level, luminance(QColor(color))))
            if (high + .05) / (low + .05) >= 4.5:
                return color
        return ink
    return (readable("#79e7da", "#005952"), readable("#c3d2e6", "#374760"),
            ink, readable("#ffd58b", "#773700"))


class RoundedDialog(QDialog):
    """Clip the entire surface, including scroll areas at high zoom."""
    def __init__(self, parent):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, False)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setBrush(QColor(self.owner.bg))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(self.rect(), 22, 22)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        path = QPainterPath()
        path.addRoundedRect(self.rect(), 22, 22)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.windowHandle():
            self.windowHandle().startSystemMove()
        else:
            super().mousePressEvent(event)


class FocusIndicator(QObject):
    keyboard = True

    def mark(self, widget):
        if isinstance(widget, QWidget) and widget.property("keyboardFocus") != self.keyboard:
            widget.setProperty("keyboardFocus", self.keyboard)
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            widget.update()

    def eventFilter(self, widget, event):
        kind = event.type()
        if kind in (QEvent.Type.MouseButtonPress, QEvent.Type.KeyPress, QEvent.Type.Shortcut):
            self.keyboard = kind != QEvent.Type.MouseButtonPress
            self.mark(QApplication.focusWidget())
        elif kind == QEvent.Type.FocusIn:
            self.mark(widget)
            if self.keyboard and isinstance(widget, QWidget):
                QTimer.singleShot(0, widget, lambda: reveal_control(widget))
        if not isinstance(widget, QWidget):
            return False
        if kind == QEvent.Type.WindowStateChange and widget.isWindow():
            if widget.isMaximized() or widget.isFullScreen():
                widget.showNormal()
        if kind == QEvent.Type.Show and isinstance(widget, (QPushButton, QCheckBox, QComboBox,
                                                           QPlainTextEdit, QSlider, QLineEdit, QListWidget)):
            if not widget.accessibleName():
                label = widget.text() if isinstance(widget, (QPushButton, QCheckBox)) else widget.window().windowTitle()
                widget.setAccessibleName(label.replace("&", "") or "Поле")
            if not widget.accessibleDescription():
                widget.setAccessibleDescription(widget.toolTip() or widget.accessibleName())
        if kind != QEvent.Type.KeyPress:
            return False
        window = widget.window()
        owner = window
        while owner and not hasattr(owner, "common_action"):
            owner = owner.parentWidget()
        if not owner or isinstance(window, QMenu):
            return False
        key = QKeySequence(event.keyCombination()).toString()
        return owner.common_action(key, window)


def reveal_control(widget):
    """Qt may expose only the text caret in a scroll area. Show the control too."""
    if not widget.hasFocus():
        return
    parent = widget.parentWidget()
    while parent:
        if isinstance(parent, QScrollArea):
            viewport = parent.viewport()
            point = widget.mapTo(viewport, widget.rect().topLeft())
            for bar, start, span, room in (
                (parent.verticalScrollBar(), point.y(), widget.height(), viewport.height()),
                (parent.horizontalScrollBar(), point.x(), widget.width(), viewport.width()),
            ):
                if span > room - 8:
                    continue
                if start < 4:
                    bar.setValue(bar.value() + start - 4)
                elif start + span > room - 4:
                    bar.setValue(bar.value() + start + span - room + 4)
            # Continue through outer scroll areas at high zoom.
        parent = parent.parentWidget()


def reflow(dialog):
    """Allow scrolling if a dialog cannot fit in the available logical desktop."""
    dialog.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, False)
    dialog.ensurePolished()
    layout = dialog.layout()
    if not layout:
        return
    area = dialog.screen().availableGeometry()
    width, height = max(220, area.width()-20), max(180, area.height()-50)
    dialog.resize(min(width, dialog.width()), min(height, dialog.height()))
    if layout.minimumSize().height() <= height and layout.minimumSize().width() <= width and dialog.minimumWidth() <= width:
        return
    focus = dialog.focusWidget()
    page = QWidget()
    page.setLayout(layout)
    page.setMinimumSize(layout.minimumSize().expandedTo(dialog.minimumSize()))
    dialog.setMinimumSize(220, 180)
    shell = QVBoxLayout(dialog)
    shell.setContentsMargins(0, 0, 0, 0)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(page)
    scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    shell.addWidget(scroll)
    dialog.resize(min(dialog.width(), width), min(dialog.height(), height))
    if focus:
        focus.setFocus()


def run_window(dialog, owner):
    prior = QApplication.focusWidget()
    reflow(dialog)
    try:
        return dialog.exec()
    finally:
        if prior and prior.isVisible() and prior.isEnabled():
            prior.setFocus()


class Access:
    def common_action(self, key, window):
        def stop():
            self.speech.stop()
        methods = {
            "Ctrl+F1": lambda: self.help_from(window),
            "Alt+F1": lambda: self.where(window),
            "Ctrl+Space": self.speech.pause_resume,
            "Ctrl+Shift+R": lambda: self.say(self.speech.last),
            "Ctrl+Shift+S": stop, "Ctrl+Shift+M": self.toggle_silence,
            "Alt++": lambda: self.speech.faster(10), "Alt+=": lambda: self.speech.faster(10),
            "Alt+-": lambda: self.speech.faster(-10),
            "Shift+F8": lambda: self.toggle_voice() if window is self else self.contextual(window),
        }
        if key not in methods:
            return False
        methods[key]()
        return True

    def help_from(self, window):
        from nesty.ui.shortcuts import Shortcuts
        if isinstance(window, Shortcuts):
            window.search.setFocus()
            return
        self.cancel_voice()
        self.speech.stop()
        dialog = Shortcuts(window, self)
        run_window(dialog, self)
        dialog.deleteLater()

    def where(self, window):
        from nesty.editor.studio import describe
        focus = QApplication.focusWidget()
        label = focus.accessibleName() if focus else ""
        if window is self and self.panel.isVisible():
            try:
                location = describe(self.editor.toPlainText(), False, self.editor.textCursor().blockNumber()+1)
            except ValueError:
                location = "Строка " + str(self.editor.textCursor().blockNumber()+1)
            text = self.windowTitle() + ". " + label + ". " + location
        elif window is self:
            text = "Главная. " + label + ". Ctrl+T – курс, Ctrl+E – редактор."
        else:
            text = window.windowTitle() + ". " + label
            if getattr(window, "route", None) and window.route.isVisible():
                text += ". Карта. " + window.route.title.text()
            elif hasattr(window, "task") and hasattr(window.task, "unit"):
                text += ". " + window.task.unit + ". " + window.task.topic
            if hasattr(window, "text") and isinstance(window.text, QPlainTextEdit):
                text += ". Абзац " + str(window.text.textCursor().blockNumber()+1)
        self.say(text)
        box = QMessageBox(window)
        box.setWindowTitle("Где я нахожусь")
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(text[:800])
        box.exec()
        if focus and focus.isVisible():
            focus.setFocus()

    def init_display(self):
        self.base_style = self.styleSheet()
        menu = self.preferences_menu.addMenu("Цвета и масштаб интерфейса")
        for mode, caption in (("dark", "Тёмная тема"), ("light", "Светлая тема"), ("custom", "Свои цвета")):
            menu.addAction(caption, lambda checked=False, m=mode: self.change_display(m))
        for percent in (100, 125, 150, 175, 200):
            menu.addAction(f"Масштаб {percent}%", lambda checked=False, p=percent: self.change_display(percent=p))
        self.change_display()

    def change_display(self, mode=None, percent=None):
        prefs = self.preferences
        if mode == "custom":
            fg = QColorDialog.getColor(QColor("#ffffff"), self, "Текст")
            if not fg.isValid():
                return
            bg = QColorDialog.getColor(QColor("#000000"), self, "Фон")
            if not bg.isValid():
                return
            a, b = sorted([luminance(fg), luminance(bg)])
            if (b+.05)/(a+.05) < 4.5:
                QMessageBox.information(self, "Недостаточно контраста", "Выберите более различимые цвета.")
                return
            prefs.setValue("foreground", fg.name())
            prefs.setValue("background", bg.name())
        if mode:
            prefs.setValue("theme", mode)
        if percent:
            prefs.setValue("uiScale", percent)
        self.factor = prefs.value("uiScale", 100, type=int)/100
        self.theme = prefs.value("theme", "dark", type=str)
        self.fg, self.bg = "#eef5ff", "#132239"
        if self.theme == "light":
            self.fg, self.bg = "#101c32", "#f7faff"
        elif self.theme == "custom":
            self.fg, self.bg = prefs.value("foreground", "#ffffff"), prefs.value("background", "#000000")
        self.focus_color = {"dark": "#ffca60", "light": "#963600"}.get(self.theme, self.fg)
        size = round(14*self.factor)
        extra = f"""
        QWidget, QMenu, QComboBox, QCheckBox, QPushButton, QLabel {{font-size:{size}px; color:{self.fg};}}
        QDialog, QInputDialog, QMessageBox, QMenu, QLineEdit, QSpinBox, QComboBox, QAbstractItemView, QScrollArea, QScrollArea > QWidget > QWidget {{background:{self.bg}; color:{self.fg};}}
        QMenu::item {{padding:4px 12px;}} QMenu {{ menu-scrollable: 1; }}
        QMenu::item:selected, QComboBox QAbstractItemView::item:selected {{color:white; background:#245692;}}
        QPlainTextEdit {{background:{self.bg};color:{self.fg};selection-color:white;selection-background-color:#275ca1;}}
        QScrollArea {{border:none;}}
        """
        if self.theme != "dark":
            extra += f"""QPushButton, QPushButton:hover {{color:{self.fg};background:{self.bg};border:2px solid {self.fg};}}
                       QPushButton#tool:hover {{background:{self.bg};}}
                       QPushButton#primary, QPushButton#primary:hover {{background:{self.fg}; color:{self.bg};}}
                       QLabel#brand {{color:{self.fg};}}"""
        extra += f"""
        QPushButton[keyboardFocus=true]:focus, QPushButton#primary[keyboardFocus=true]:focus,
        QPushButton#tool[keyboardFocus=true]:focus, QCheckBox[keyboardFocus=true]:focus,
        QComboBox[keyboardFocus=true]:focus, QLineEdit[keyboardFocus=true]:focus,
        QPlainTextEdit[keyboardFocus=true]:focus, QListWidget[keyboardFocus=true]:focus,
        QSlider[keyboardFocus=true]:focus {{border:2px solid {self.focus_color};}}
        QPushButton#primary[keyboardFocus=true]:focus {{background:{self.focus_color};color:{self.bg};}}
        """
        if self.theme == "custom":
            extra += f"QPushButton[keyboardFocus=true]:focus {{background:{self.bg}; color:{self.fg}; border:3px dashed {self.fg};}}"
        self.setStyleSheet(self.base_style + extra)
        self.recolor_buttons()
        for b in self.findChildren(QPushButton, "tool"):
            side = round(34*self.factor)
            b.setFixedSize(side, side)
            b.setIconSize(b.size()*.55)
        area = self.screen().availableGeometry()
        side = round(self.base_side * self.factor)
        center = self.geometry().center()
        self.setFixedSize(min(side, area.width()-32), min(side, area.height()-48))
        self.move(max(area.left(), min(center.x()-self.width()//2, area.right()-self.width())),
                  max(area.top(), min(center.y()-self.height()//2, area.bottom()-self.height())))
        self.apply_access()
        if self.width() < 390*self.factor or self.height() < 370*self.factor:
            if not hasattr(self, "small_scroll"):
                content = QWidget()
                content.setLayout(self.layout())
                scroll = QScrollArea()
                scroll.setWidgetResizable(True)
                scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                scroll.setWidget(content)
                shell = QVBoxLayout(self)
                shell.setContentsMargins(0, 0, 0, 0)
                shell.addWidget(scroll)
                self.small_scroll = scroll
        if hasattr(self, "small_scroll"):
            self.small_scroll.widget().setMinimumSize(round(335*self.factor), round(375*self.factor))
        self.update()

    def field_focus(self):
        if self.contrast.isChecked():
            return "#ffca60"
        return getattr(self, "focus_color", "#ffca60")

    def field_colors(self):
        if self.contrast.isChecked() or self.theme == "dark":
            return "background:black; color:white;"
        return f"background:{self.bg};color:{self.fg};"
