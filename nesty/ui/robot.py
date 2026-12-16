"""Vector artwork in a 260 × 240 coordinate system."""

from math import exp, sin
from time import monotonic

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

MOODS = {
    "ready": "Готов к работе",
    "happy": "Готово!",
    "thinking": "Размышляю…",
    "curious": "Мне интересно",
    "hello": "Привет!",
    "sleep": "Сплю",
    "error": "Ошибка",
}


def gradient(top, bottom, y, height):
    brush = QLinearGradient(0, y, 0, y + height)
    brush.setColorAt(0, QColor(top))
    brush.setColorAt(1, QColor(bottom))
    return brush


class Robot(QWidget):
    def __init__(self):
        super().__init__()
        self.motion = True
        self.timer = QTimer(self, interval=50)
        self.timer.timeout.connect(self.update)
        self.pose("ready")

    def pose(self, state):
        self.state = state
        self.start = monotonic()
        self.setAccessibleName("Nesty. " + MOODS[state])
        self.update()

    def animate(self, enabled):
        self.motion = enabled
        if enabled and self.isVisible():
            self.timer.start()
        else:
            self.timer.stop()
        self.update()

    def showEvent(self, event):
        self.animate(self.motion)

    def hideEvent(self, event):
        self.timer.stop()

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.translate(self.width() / 2, self.height() / 2)
            scale = min(self.width() / 260, self.height() / 240)
            p.scale(scale, scale)
            p.translate(-120, -120)
            self.draw(p, monotonic() - self.start if self.motion else 0)

    def draw(self, p, t):
        state = self.state
        asleep = state == "sleep"
        happy = state in ("hello", "happy")
        accent = {"error": "#ff767e", "thinking": "#ffcf42"}.get(state, "#67f6ed")
        limbs = gradient("#8291a7", "#566379", 130, 86)
        bob = (1.5 if asleep else 4) * sin(t * (1.6 if asleep else 2.6))
        if state == "happy":
            bob -= 10 * abs(sin(6 * t)) * exp(-2 * t)

        def box(x, y, w, h, r, color):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(color) if isinstance(color, str) else color)
            p.drawRoundedRect(QRectF(x, y, w, h), r, r)

        def stroke(color, width):
            p.setPen(
                QPen(
                    QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap
                )
            )
            p.setBrush(Qt.BrushStyle.NoBrush)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#80050911"))
        p.drawEllipse(QPointF(120, 229), 61 + bob, 6)
        p.translate(0, bob)
        for x in (82, 127):
            box(x, 183, 31, 33, 10, limbs)
        for x in (61, 179):
            p.save()
            p.translate(x, 142)
            if x == 61:
                if state == "hello":
                    p.rotate(123 + 19 * sin(9 * t))
                elif state == "happy":
                    p.rotate(22 + 7 * sin(5 * t))
            elif state == "thinking":
                p.rotate(-38 + 4 * sin(3 * t))
            elif state == "curious":
                p.rotate(-21 + 3 * sin(2 * t))
            box(-12, -12, 24, 60, 11, limbs)
            p.restore()
        box(77, 121, 86, 80, 16, gradient("#8696ae", "#b3c1d3", 121, 80))
        box(101, 141, 38, 12, 6, "#54687e")
        box(103, 143, 34, 8, 4, accent)
        glow = QRadialGradient(120, 147, 30)
        glow.setColorAt(0, QColor(accent))
        glow.setColorAt(1, QColor("transparent"))
        p.setOpacity(0.28 + 0.15 * sin(t * 4))
        box(90, 117, 60, 60, 30, glow)
        p.setOpacity(1)
        if state == "curious":
            p.translate(120, 125)
            p.rotate(-10 + 2 * sin(3 * t))
            p.translate(-120, -125)
        elif state == "error":
            p.translate(6 * sin(35 * t) * exp(-4 * t), 0)
        elif asleep:
            p.translate(0, 5)
        box(38, 15, 164, 112, 33, gradient("#e3ecf8", "#8999b2", 15, 112))
        box(39, 16, 162, 110, 32, gradient("#b9c7da", "#8d9cb3", 16, 110))
        box(49, 26, 142, 90, 25, gradient("#080f1c", "#172337", 26, 90))
        for x in (89, 151):
            ink = "#d5e7ff"
            if state == "error":
                stroke(accent, 6)
                for d in (-12, 12):
                    p.drawLine(x - 12, 71 - d, x + 12, 71 + d)
            elif happy:
                stroke(ink, 8)
                p.drawArc(QRectF(x - 14, 63, 28, 36), 15 * 16, 150 * 16)
            elif asleep or t % 4.1 > 3.96:
                stroke(ink, 6)
                p.drawLine(x - 13, 77, x + 13, 77)
            else:
                h = 47 if state == "curious" and x == 89 else 38
                y = 57 if state == "thinking" else 71
                dx = 10 * sin(3 * t) if state == "thinking" else 0
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(ink))
                p.drawEllipse(QPointF(x + dx, y), 10, h / 2)
