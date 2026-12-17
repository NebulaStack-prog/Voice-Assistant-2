"""Decorative vector scenes for the Academy route, drawn in local coordinates."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF, QLinearGradient, QRadialGradient, QPainterPath

MINT = "#74eade"
ICE = "#e3f5ff"
BLUE = "#679bc6"
DEEP = "#12273e"
GOLD = "#ffca60"


def scene(p, number, x, y, scale):
    p.save()
    p.translate(x, y)
    p.scale(scale, scale)
    p.setPen(Qt.PenStyle.NoPen)

    def disc(x, y, radius, color):
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(x, y), radius, radius)

    def polygon(color, *pairs):
        p.setBrush(QColor(color))
        p.drawPolygon(QPolygonF([QPointF(*point) for point in pairs]))

    def orbit(w, h, color, width=2, start=0, angle=360):
        p.save()
        p.setPen(QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(-w, -h, 2 * w, 2 * h), start * 16, angle * 16)
        p.restore()

    glow = QRadialGradient(0, 0, 57)
    shade = QColor(GOLD if number == 2 else MINT)
    shade.setAlpha(45)
    glow.setColorAt(0, shade)
    shade.setAlpha(0)
    glow.setColorAt(1, shade)
    p.setBrush(glow)
    p.drawEllipse(QPointF(), 57, 57)
    if number == 0:
        p.rotate(32)
        polygon(GOLD, (-7, 17), (0, 41), (7, 17))
        polygon(ICE, (-4, 17), (0, 30), (4, 17))
        for sign in (-1, 1):
            polygon(MINT, (sign * 8, -3), (sign * 20, 12), (sign * 21, 24), (sign * 6, 14))
        hull = QPainterPath(QPointF(0, -35))
        hull.cubicTo(16, -22, 14, 7, 8, 18)
        hull.lineTo(-8, 18)
        hull.cubicTo(-14, 7, -16, -22, 0, -35)
        p.fillPath(hull, QColor(ICE))
        polygon(BLUE, (0, -35), (-9, -20), (9, -20))
        disc(0, -7, 8, DEEP)
        disc(0, -7, 5, MINT)
        disc(-2, -9, 1.6, ICE)
        for a, b in [(-6, 35), (5, 42), (-1, 51)]:
            disc(a, b, 1.4, GOLD)
    elif number == 1:
        p.rotate(-19)
        orbit(42, 10, BLUE, 3)
        gradient = QLinearGradient(0, -26, 0, 26)
        for stop, color in [
            (0, ICE),
            (0.35, MINT),
            (0.36, "#4dafbc"),
            (0.6, BLUE),
            (0.61, "#37678c"),
            (1, DEEP),
        ]:
            gradient.setColorAt(stop, QColor(color))
        p.setBrush(gradient)
        p.drawEllipse(QPointF(), 26, 26)
        orbit(42, 10, ICE, 3, 180, 180)
        disc(27, -25, 4, GOLD)
    elif number == 2:
        p.rotate(-14)
        orbit(46, 8, "#ed9551", 3)
        orbit(37, 6, GOLD, 4)
        orbit(22, 22, "#e77d42", 6)
        orbit(21, 21, "#fff0bf", 2)
        disc(0, 0, 19, "#040914")
        orbit(45, 8, GOLD, 2, 180, 180)
        orbit(37, 6, "#fff1c1", 3, 180, 180)
        orbit(16, 16, GOLD, 1, 196, 141)
    elif number == 3:
        p.rotate(26)
        p.setBrush(QColor(ICE))
        p.drawRoundedRect(QRectF(-10, -13, 20, 26), 4, 4)
        for sign in (-1, 1):
            p.setBrush(QColor(BLUE))
            p.drawRect(QRectF(sign * 23 - 12, -10, 24, 20))
            p.setPen(QPen(QColor(DEEP), 1))
            for z in (19, 27):
                p.drawLine(sign * z, -10, sign * z, 10)
            p.drawLine(sign * 11, 0, sign * 35, 0)
            p.setPen(Qt.PenStyle.NoPen)
        disc(0, 0, 6, DEEP)
        disc(0, 0, 3, MINT)
        p.setBrush(QColor(GOLD))
        p.drawPie(QRectF(-14, -38, 28, 26), 180 * 16, 180 * 16)
        disc(0, -29, 2.5, ICE)
    elif number == 4:
        p.rotate(-28)
        polygon("#3d7294", (-24, 0), (43, -13), (4, 0), (36, 7), (-19, 12))
        polygon(MINT, (-20, 1), (48, -8), (-14, 9))
        disc(-19, 6, 14, BLUE)
        disc(-19, 6, 10, ICE)
        disc(-22, 3, 4, "#ffffff")
    elif number == 5:
        disc(0, 0, 28, "#94afce")
        disc(-5, -4, 24, "#cfe4ee")
        for a, b, r in [(-12, -10, 6), (11, 4, 5), (-8, 12, 3), (7, -17, 3)]:
            disc(a, b, r, BLUE)
        disc(28, -21, 6, MINT)
    else:
        p.rotate(-18)
        for i in range(3):
            orbit(39, 14, [ICE, MINT, BLUE][i], 1.6)
            disc(39, 0, 4, GOLD)
            p.rotate(60)
        disc(0, 0, 9, MINT)
    p.restore()
