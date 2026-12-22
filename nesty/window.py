import re
import sys
from pathlib import Path
from math import sqrt

from PySide6.QtCore import (
    QObject,
    QEvent,
    QIODevice,
    QSaveFile,
    QLocale,
    QPoint,
    QPointF,
    QRectF,
    QSettings,
    QSize,
    Qt,
    QTimer,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QIcon,
    QKeySequence,
    QPainter,
    QPen,
    QPixmap,
    QRadialGradient,
    QShortcut,
    QTextCursor,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtTextToSpeech import QTextToSpeech
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QInputDialog,
    QMessageBox,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from nesty.editor.engine import Bandit, run, spoken_code
from nesty.academy.study import Study
from nesty.academy.mission import Mission
from nesty.core.profiles import Profiles
from nesty.academy import assignments

from nesty.academy import courses

from nesty.editor.studio import narrate_source, Replay, change_text, describe, hint, python_phrase, translate
from nesty.audio.speech import Speech, Tone, VOICES, available
from nesty.ui.reading import Panel
from nesty.academy.academy import Academy

HELP = """Nesty · Справка
Ctrl+Alt+O – открыть задание преподавателя. Создание задания и экспорт прогресса – в меню F2.
Ctrl+1 – демо «Сервер на Pixel». Ctrl+T – курс, Ctrl+Y – тренажёр печати, Ctrl+P – прогресс.
В курсе Alt+1 и Alt+2 выбирают раздел и задание. Alt+3 – текст, Alt+4 – ответ, Alt+5 – результат.
Ctrl+Enter – проверить или продолжить. F3 – подсказка, повторно – решение.
F1 – повторить, F8 – ответить голосом, Ctrl+L – прочитать ответ.
Ctrl+J – рекомендованное задание. Ctrl+K – самопроверка. Ctrl+E – открыть пример в редакторе.
Ctrl+Shift+M – выключить или включить встроенную речь. Ctrl+плюс и Ctrl+минус меняют размер текста. Ctrl+0 – сброс.
F11 – развернуть или свернуть рабочую область. F2 – профили и голоса Ирина и Денис.
Alt+F7 – шаг назад, Ctrl+F7 – история значений. Ctrl+I – карта программы.
Ctrl+B – перевести NLang в учебный Python. Комментарии не переносятся.
В редакторе Ctrl+Shift+L читает также карту и историю. Ctrl+J – перейти к выводу.

Ctrl+H – обучение. F2 – настройки и инструменты. Ctrl+E – редактор.
Ctrl+N – пустой NLang. Ctrl+Shift+N – пример Python.
Ctrl+O – открыть. Ctrl+S – сохранить. F12 – копия.
Ctrl+R – запуск. F7 – один шаг. Shift+F7 – сброс.
Ctrl+G – к строке. F4 – к ошибке. F6 – прочитать строку.
Ctrl+L – прочитать текст. Ctrl+Shift+L – результат.
Ctrl+Shift+S – остановить озвучивание.
Ctrl+D – документы. Ctrl+M – субтитры, затем F8 для начала и остановки.

F8 – команда, F9 – диктовка строки NLang или Python.
После сигнала говорите до 6 секунд. Esc отменяет.
Примеры для F9
Создай переменную икс со значением пять
Прибавь один к икс
Вычти один из переменной икс
Умножь переменную икс на два
Повтори пять раз
Конец цикла
Выведи икс
Покажи значение переменной икс
Икс равно двадцать пять
Икс плюс два
Если икс больше или равно десяти
Иначе
Конец условия
Пока икс больше нуля
Конец пока
Имена – икс, игрек, зет, сумма. Числа от нуля до ста.
NLang: set x to 10, x += 2, x = x * 3, print x + 1.
Сравнения: >, <, >=, <=, ==, !=. Деление / и // целочисленное.
F8 понимает варианты команд, например «Выполни код» и «Озвучь вывод».
Запуск, создание и сброс голосом требуют Enter.
Enter вставляет строку, Esc отменяет. Ctrl+Z отменяет вставку.

Учебный Python поддерживает присваивания, целые числа, одну операцию в выражении, print, if, while и for i in range(n). Импорты и произвольные функции недоступны.
При ошибке микрофона проверьте устройство по умолчанию и разрешения Windows. Для исходников установите модель через python prepare_voice.py.
"""
from nesty.audio.voice import COMMANDS, Listener
from nesty.ui.robot import MOODS, Robot

EXAMPLE = """set s to 0
set i to 1
repeat 10 times
    s += i
    i += 1
end repeat
print s"""

ICONS = {
    "mic": "M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0Z M5 11v1a7 7 0 0 0 14 0v-1 M12 19v3 M9 22h6",
    "brand": "M2 10v4 M7 6v12 M12 2v20 M17 7v10 M22 10v4",
    "min": "M5 12h14",
    "close": "M6 6l12 12 M18 6L6 18",
    "options": "M3 7h3m6 0h9M3 17h10m6 0h2 M6 7a3 3 0 1 0 6 0a3 3 0 1 0 -6 0 M13 17a3 3 0 1 0 6 0a3 3 0 1 0 -6 0",
    "code": "M7 6l-6 6 6 6 M17 6l6 6-6 6 M14 3l-4 18",
    "face": "M2 12a10 10 0 1 0 20 0a10 10 0 1 0 -20 0 M8 10v1 M16 10v1 M8 15q4 4 8 0",
    "back": "M11 5l-7 7 7 7 M4 12h16",
    "play": "M6 3l14 9-14 9Z",
    "sound": "M2 9h4l5-5v16l-5-5H2Z M15 8q4 4 0 8 M18 5q7 7 0 14",
    "stop": "M5 5h14v14H5Z",
}


def icon(name, color="#d3e2f5"):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
    <path d="{ICONS[name]}" stroke="{color}" stroke-width="2" fill="none"
    stroke-linecap="round" stroke-linejoin="round"/></svg>'''
    pix = QPixmap(72, 72)
    pix.fill(Qt.GlobalColor.transparent)
    with QPainter(pix) as painter:
        QSvgRenderer(svg.encode()).render(painter)
    return QIcon(pix)


def button(name, action, symbol=None, primary=False, compact=False):
    b = QPushButton("" if compact else (" " if symbol else "") + name)
    b.setAccessibleName(name)
    b.setToolTip(name)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(action)
    if symbol:
        b.setProperty('iconName', symbol)
        b.setIcon(icon(symbol, "#08232c" if primary else "#d3e2f5"))
        b.setIconSize(QSize(18, 18))
    if compact:
        b.setFixedSize(34, 34)
        b.setObjectName("tool")
    if primary:
        b.setObjectName("primary")
    return b


def side_for(area):
    return min(
        area.width(),
        area.height(),
        max(400, round(sqrt(area.width() * area.height()) / 2)),
    )


from nesty.ui.access import Access, COMMON, FocusIndicator, run_window
HELP = COMMON + HELP


from nesty.editor.workspace import Workspace, CodeField


from nesty.audio.commands import Commands


class Window(Workspace, Commands, Access, QWidget):
    def __init__(self, preferences=None):
        super().__init__()
        app = QApplication.instance()
        if not hasattr(app, "focus_indicator"):
            app.focus_indicator = FocusIndicator(app)
            app.installEventFilter(app.focus_indicator)
        self.help_text = HELP + "\n\nКоманды F8\n" + "\n".join(COMMANDS)
        self.python_mode = False
        self.debugger = None
        self.listener = None
        self.setWindowTitle("Nesty · NLang")
        self.setWindowIcon(QIcon(str(Path(__file__).resolve().parents[1] / "VA2.jpg")))
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        area = self.screen().availableGeometry()
        side = side_for(area)
        self.setFixedSize(side, side)
        self.move(area.center() - self.rect().center())
        self.preferences = (
            preferences if preferences is not None else QSettings("NESTIMS", "Nesty")
        )
        self.preferences = Profiles(self.preferences)
        self.agent = Bandit()
        self.pending = None
        self.tone = Tone(self)
        self.speech = Speech(self)
        self.speech.fallback.connect(self.fallback)
        self.backup = QTimer(self, singleShot=True, interval=800)
        self.backup.timeout.connect(self.save_draft)
        self.speech.setLocale(QLocale("ru_RU"))
        for candidate in self.speech.availableVoices():
            if candidate.locale().language() == QLocale.Language.Russian:
                self.speech.setVoice(candidate)
                break
        self.speech.errorOccurred.connect(self.voice_error)
        self.setStyleSheet("""
            QWidget {color:#eef5ff; font: 14px "Segoe UI", "DejaVu Sans";}
            QLabel {background:transparent;}
            QLabel#brand {font-size:17px; font-weight:700; letter-spacing:2px;}
            QPushButton {background:#202d41; border:2px solid transparent;
                         padding:5px 9px; border-radius:12px; font-weight:600;}
            QPushButton:hover {background:#32435b;}
            QPushButton#tool {padding:0; background:transparent;}
            QPushButton#tool:hover {background:#29394d;}
            QPushButton#primary {background:#74eade; color:#08232c;}
            QPushButton#primary:hover {background:#9dfbf2;}
            QPushButton:disabled {color:#97a9c1; background:#182333;}
            QPushButton[keyboardFocus=true]:focus, QPushButton#primary[keyboardFocus=true]:focus, QPlainTextEdit[keyboardFocus=true]:focus {border:2px solid #ffca60;}
            QPlainTextEdit {background:#0b111e; border:2px solid #30415b; border-radius:10px;
                            font:15px "Consolas", "DejaVu Sans Mono"; padding:4px;}
            QInputDialog, QMessageBox {background:#162135;}
            QMenu {background:#162135; border:1px solid #354258; padding:5px;}
            QMenu::item {padding:7px 22px;}
            QMenu::item:selected {background:#304661;}
            QScrollBar:vertical {background:#0b111e; width:10px;}
            QScrollBar::handle:vertical {background:#587086; min-height:16px; border-radius:4px;}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0;}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {background:transparent;}
        """)
        layout = QVBoxLayout(self)
        layout.setSpacing(3)
        top = QHBoxLayout()
        layout.addLayout(top)
        logo = QLabel()
        logo.setPixmap(self.windowIcon().pixmap(24, 24))
        top.addWidget(logo)
        title = QLabel("NESTY")
        title.setObjectName("brand")
        top.addWidget(title)
        top.addStretch()
        self.mic = button("Голосовая команда", self.toggle_voice, "mic", compact=True)
        self.mic.setAccessibleName("Голосовая команда, F8")
        self.mic.setToolTip("Голосовая команда · F8. Справка · F1")
        top.addWidget(self.mic)
        self.options = button("Настройки", self.settings, "options", compact=True)
        for b in (
            self.options,
            button("Свернуть", self.showMinimized, "min", compact=True),
            button("Закрыть", self.close, "close", compact=True),
        ):
            top.addWidget(b)
        self.robot = Robot()
        layout.addWidget(self.robot, 1)
        self.status = QLabel()
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status)
        self.caption = QLabel("Ctrl+T · Курс   F1 · Справка   F2 · Настройки")
        self.caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.caption.setStyleSheet("color:#b1c2da; font-size:13px")
        self.caption.setWordWrap(False)
        layout.addWidget(self.caption)
        self.home = QWidget()
        home_box = QVBoxLayout(self.home)
        home_box.setContentsMargins(0, 0, 0, 0)
        self.demo = button("Демо · Сервер на Pixel · Ctrl+1", self.mission)
        home_box.addWidget(self.demo)
        row = QHBoxLayout()
        home_box.addLayout(row)
        row.setSpacing(12)
        self.course_button = button("Курс", lambda: self.study(), "face", True)
        self.course_button.setAccessibleName("Курс информатики и программирования, Ctrl+T")
        self.open_editor = button("Редактор", lambda: self.switch(True), "code")
        for b in (self.course_button, self.open_editor):
            row.addWidget(b, 1)
        layout.addWidget(self.home)
        self.build_editor(layout)
        self.init_display()
        self.idle = QTimer(self, singleShot=True, interval=90000)
        self.idle.timeout.connect(lambda: self.pose("sleep"))
        self.greeting = QTimer(self, singleShot=True, interval=2200)
        self.greeting.timeout.connect(lambda: self.pose("ready"))
        self.switch(False)
        self.pose("hello")
        self.greeting.start()
        for key, fn in [
            ("Ctrl+R", self.execute),
            ("Ctrl+L", self.read_code),
            ("Ctrl+Shift+L", self.read_result),
            ("Ctrl+Shift+S", self.speech.stop),
            ("Ctrl+E", lambda: self.switch(self.panel.isHidden())),
            ("Esc", self.escape),
            ("F1", self.voice_help),
            ("Ctrl+H", self.academy),
            ("F8", self.toggle_voice),
            ("F9", self.dictate),
            ("Ctrl+D", self.show_panel),
            ("Ctrl+M", lambda: self.show_panel(True)),
            ("F7", self.step),
            ("Shift+F7", self.reset_debug),
            ("F2", self.settings),
            ("Ctrl+T", self.study),
            ("Ctrl+1", self.mission),
            ("Ctrl+Alt+O", lambda: assignments.load(self)),
            ("Ctrl+P", lambda: self.study("report")),
            ("Ctrl+Y", lambda: self.study("type")),
            ("Ctrl+Shift+M", self.toggle_silence),
            ("Ctrl++", lambda: self.zoom(1)),
            ("Ctrl+=", lambda: self.zoom(1)),
            ("Ctrl+-", lambda: self.zoom(-1)),
            ("Ctrl+0", lambda: self.zoom(0)),
            ("F11", self.expand),
            ("Alt+F7", self.backward),
            ("Ctrl+F7", self.timeline),
            ("Ctrl+I", self.structure),
            ("Ctrl+B", self.to_python),
            ("Ctrl+J", self.focus_result),
            ("F4", self.go_to_error),
        ]:
            QShortcut(QKeySequence(key), self, activated=fn)

    def build_editor(self, layout):
        self.panel = QWidget()
        layout.addWidget(self.panel, 4)
        col = QVBoxLayout(self.panel)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        row = QHBoxLayout()
        col.addLayout(row)
        row.addWidget(
            button("К Nesty", lambda: self.switch(False), "back", compact=True)
        )
        self.path = None
        self.file_button = QPushButton("Файл")
        menu = QMenu(self.file_button)
        for label, key, fn in [
            ("Создать NLang", "Ctrl+N", self.new_file),
            ("Пример Python", "Ctrl+Shift+N", self.new_python),
            ("Открыть…", "Ctrl+O", self.open_file),
            ("Сохранить", "Ctrl+S", self.save_file),
            ("Сохранить как…", "F12", lambda: self.save_file(True)),
            ("К строке…", "Ctrl+G", self.go_to_line),
            ("Прочитать строку", "F6", self.read_line),
        ]:
            action = menu.addAction(label + "\t" + key)
            action.triggered.connect(fn)
            QShortcut(QKeySequence(key), self, activated=fn)
        menu.addSeparator()
        menu.addAction("Диктовка · F9", self.dictate)
        menu.addAction("Шаг · F7", self.step)
        menu.addAction("Шаг назад · Alt+F7", self.backward)
        menu.addAction("История · Ctrl+F7", self.timeline)
        menu.addAction("Структура · Ctrl+I", self.structure)
        menu.addAction("Перевести в Python · Ctrl+B", self.to_python)
        menu.addAction("Восстановить черновик", self.restore_draft)
        menu.addAction("Сбросить отладку · Shift+F7", self.reset_debug)
        self.file_button.setMenu(menu)
        row.addWidget(self.file_button)
        row.addStretch()
        row.addWidget(
            button("Читать код · Ctrl+L", self.read_code, "sound", compact=True)
        )
        row.addWidget(button("Запуск", self.execute, "play", True))
        self.editor = CodeField(EXAMPLE)
        self.init_workspace(menu.addMenu("Редактирование и вкладки"))
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText("Запустите код клавишами Ctrl+R")
        for field, name in [
            (self.editor, "Редактор NLang"),
            (self.output, "Результат и диагностика"),
        ]:
            field.setAccessibleName(name)
            field.setTabChangesFocus(True)
            field.setMinimumHeight(45)
        col.addWidget(self.editor, 3)
        row = QHBoxLayout()
        col.addLayout(row)
        self.result_title = QLabel("Результат")
        row.addWidget(self.result_title)
        self.jump = button("К ошибке", self.go_to_error)
        self.jump.hide()
        self.result_title.show()
        row.addWidget(self.jump)
        row.addStretch()
        row.addWidget(
            button(
                "Читать результат · Ctrl+Shift+L",
                self.read_result,
                "sound",
                compact=True,
            )
        )
        row.addWidget(
            button(
                "Остановить речь · Ctrl+Shift+S", self.speech.stop, "stop", compact=True
            )
        )
        col.addWidget(self.output, 2)
        row = QHBoxLayout()
        col.addLayout(row)
        self.feedback = []
        for label, reward in (("Не помогло", -1), ("Помогло", 1)):
            b = button(label, lambda checked=False, r=reward: self.rate(r))
            row.addWidget(b)
            self.feedback.append(b)
        self.clear_rating()
        self.preferences_menu = QMenu(self)
        self.setup_commands()
        self.preferences_menu.addAction("Курс · Ctrl+T", self.study)
        self.preferences_menu.addAction("Тренажёр печати · Ctrl+Y", lambda: self.study("type"))
        self.preferences_menu.addAction("Прогресс · Ctrl+P", lambda: self.study("report"))
        self.preferences_menu.addAction("Знакомство · Ctrl+H", self.academy)
        self.preferences_menu.addAction("Эмоции", self.choose_mood)
        self.preferences_menu.addAction("Справка · Ctrl+F1", self.voice_help)
        self.preferences_menu.addAction("Документы · Ctrl+D", lambda: self.show_panel())
        self.preferences_menu.addAction("Субтитры · Ctrl+M", lambda: self.show_panel(True))
        self.preferences_menu.addAction("Профили учеников", lambda: self.preferences.choose(self))
        classroom = self.preferences_menu.addMenu("Класс")
        classroom.addAction("Открыть задание · Ctrl+Alt+O", lambda: assignments.load(self))
        teacher = classroom.addAction("Режим преподавателя")
        self.teacher = teacher
        teacher.setCheckable(True)
        teacher.setChecked(self.preferences.value("teacher", False, type=bool))
        construct = classroom.addAction("Конструктор курса", lambda: courses.build(self))
        single = classroom.addAction("Создать задание из кода", lambda: assignments.create(self))
        for action in (construct, single):
            action.setVisible(teacher.isChecked())
            teacher.toggled.connect(action.setVisible)
        teacher.toggled.connect(lambda value: self.preferences.setValue("teacher", value))
        classroom.addAction("Сохранить отчёт о прогрессе", lambda: assignments.export_progress(self))
        profiles = self.preferences_menu.addMenu("Профиль доступности")
        for label, mode in [("Экранный диктор", "reader"), ("Голос Nesty", "voice"),
                            ("Крупный контрастный текст", "large"), ("Обычный", "default")]:
            profiles.addAction(label, lambda checked=False, m=mode: self.profile(m))
        self.silent = self.option("silent", "Без встроенной речи · Ctrl+Shift+M")
        self.silent.toggled.connect(lambda _: self.speech.stop())
        self.narrate = self.option("narrate", "Читать задания курса", True)
        self.preferences_menu.addAction("Выбор и настройка голоса", self.voice_settings)
        self.voice_actions = {}
        for key, name in VOICES.items():
            action = self.preferences_menu.addAction(f"Голос {name} · Piper")
            action.setCheckable(True)
            action.triggered.connect(lambda enabled, k=key: self.voice_choice(k, enabled))
            self.voice_actions[key] = action
        self.sync_voices()
        self.brief = self.option("brief", "Кратко читать шаги отладки")
        self.tones = self.option("tones", "Звуки шагов отладки")
        self.recovery = self.option("recovery", "Сохранять локальный черновик", True)
        self.recovery.toggled.connect(self.draft_option)
        self.large = self.option("large", "Крупный код и вывод")
        self.contrast = self.option("contrast", "Контрастный редактор")
        self.slow = self.option("slow", "Замедлить чтение")
        for option in (self.large, self.contrast, self.slow):
            option.toggled.connect(self.apply_access)
        self.apply_access()
        self.auto = self.option("speech", "Озвучивать результат")
        self.learn = self.option("learn", "Адаптивные подсказки")
        self.learn.toggled.connect(self.clear_rating)
        self.motion = self.option("motion", "Анимация", True)
        self.motion.toggled.connect(self.robot.animate)
        self.robot.animate(self.motion.isChecked())
        self.editor.document().modificationChanged.connect(self.update_title)
        self.update_title()
        self.editor.textChanged.connect(self.edited)
        self.error_line = None

    def update_title(self):
        name = self.path.name if self.path else "Без имени"
        dirty = self.editor.document().isModified()
        lang = "Python" if self.python_mode else "NLang"
        self.setWindowTitle(f"{self.page+1}/{len(self.pages)} · {name}{' *' if dirty else ''} – Nesty · {lang}")
        self.file_button.setText(("Py" if self.python_mode else "Файл") + (" *" if dirty else ""))
        description = name + (", есть изменения" if dirty else "")
        self.file_button.setToolTip(description)
        self.file_button.setAccessibleName("Файл, " + description)
        self.editor.setAccessibleDescription(lang + ", " + description)

    def confirm_changes(self):
        if not self.editor.document().isModified():
            return True
        box = QMessageBox(self)
        box.setWindowTitle("Несохранённые изменения")
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText("Сохранить изменения в программе «" +
                    (self.path.name if self.path else "Без имени") + "»?")
        role = QMessageBox.ButtonRole
        save = box.addButton("Сохранить", role.AcceptRole)
        discard = box.addButton("Не сохранять", role.DestructiveRole)
        cancel = box.addButton("Отмена", role.RejectRole)
        box.setDefaultButton(save)
        box.setEscapeButton(cancel)
        box.exec()
        return box.clickedButton() is discard or (box.clickedButton() is save and self.save_file())

    def closeEvent(self, event):
        if getattr(self, "installation", None):
            QMessageBox.information(self, "Голоса", "Дождитесь завершения установки голоса.")
            event.ignore()
            return
        self.wake_timer.stop()
        self.cancel_voice()
        if self.listener is not None:
            self.listener.wait()
        if self.confirm_all():
            self.clear_draft()
            for worker in list(self.background_workers):
                worker.wait()
            self.speech.shutdown()
            self.tone.wait()
            event.accept()
        else:
            event.ignore()

    def load_program(self, path, source, python=False):
        self.set_python(python)
        self.speech.stop()
        self.path = path
        self.editor.setPlainText(source)
        self.pages[self.page].edits.clear()
        self.save_draft()
        self.output.clear()
        self.update_title()
        self.switch(True)

    def new_file(self):
        if self.confirm_changes():
            self.load_program(None, "")

    def open_file(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "Открыть программу", str(self.path or ""), "Программы (*.nlang *.py *.txt)"
        )
        if not filename:
            return
        path = Path(filename)
        try:
            with path.open("r", encoding="utf-8-sig") as stream:
                source = stream.read(50001)
            if len(source) > 50000 or "\x00" in source:
                raise ValueError("Нужен текстовый файл до 50 000 символов.")
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Не удалось открыть файл", f"Ожидается текст UTF-8.\n{error}")
            return
        if self.path or self.editor.document().isModified():
            self.add_page()
        self.load_program(path, source, path.suffix.lower() == ".py")

    def save_file(self, save_as=False):
        path = self.path
        if save_as or path is None:
            filename, _ = QFileDialog.getSaveFileName(
                self, "Сохранить программу", str(path or ("Программа.py" if self.python_mode else "Программа.nlang")),
                "Python (*.py)" if self.python_mode else "NLang (*.nlang)"
            )
            if not filename:
                return False
            path = Path(filename)
        source = self.editor.toPlainText()
        if len(source) > 50000 or "\x00" in source:
            QMessageBox.warning(self, "Не удалось сохранить файл",
                                "Допускается до 50 000 символов без нулевого символа.")
            return False
        data = source.encode("utf-8")
        target = QSaveFile(str(path))
        if (not target.open(QIODevice.OpenModeFlag.WriteOnly)
                or target.write(data) != len(data) or not target.commit()):
            QMessageBox.warning(self, "Не удалось сохранить файл", target.errorString())
            return False
        self.path = path
        self.editor.document().setModified(False)
        self.save_draft()
        self.update_title()
        self.pose("happy", "Сохранено")
        return True

    def go_to_line(self):
        self.switch(True)
        number, ok = QInputDialog.getInt(self, "К строке", "Номер строки",
                                         self.editor.textCursor().blockNumber() + 1,
                                         1, self.editor.blockCount())
        if ok:
            self.editor.setTextCursor(QTextCursor(self.editor.document().findBlockByNumber(number - 1)))
            self.editor.centerCursor()
            self.editor.setFocus()
            if self.auto.isChecked():
                self.read_line()

    def read_line(self):
        if self.panel.isHidden():
            self.switch(True)
        block = self.editor.textCursor().block()
        spaces = len(block.text()) - len(block.text().lstrip())
        if spaces:
            self.say(f"Строка {block.blockNumber()+1}. Отступ {spaces}. " + spoken_code(block.text()))
            return
        self.say(f"Строка {block.blockNumber() + 1}. {spoken_code(block.text().strip()) or 'Пустая строка'}")

    def option(self, key, title, default=False):
        action = QAction(title, self.preferences_menu)
        action.setCheckable(True)
        action.setChecked(self.preferences.value(key, default, type=bool))
        action.toggled.connect(lambda value: self.preferences.setValue(key, value))
        self.preferences_menu.addAction(action)
        return action

    def settings(self):
        self.preferences_menu.exec(
            self.options.mapToGlobal(self.options.rect().bottomLeft())
        )

    def go_to_error(self):
        if self.error_line is None:
            return
        if self.panel.isHidden():
            self.switch(True)
        block = self.editor.document().findBlockByNumber(self.error_line - 1)
        cursor = QTextCursor(block)
        cursor.select(QTextCursor.SelectionType.LineUnderCursor)
        self.editor.setTextCursor(cursor)
        self.editor.centerCursor()
        self.editor.setFocus()

    def choose_mood(self):
        menu = QMenu(self)
        for state, name in zip(
            MOODS,
            (
                "Обычный",
                "Радость",
                "Размышление",
                "Интерес",
                "Приветствие",
                "Сон",
                "Ошибка",
            ),
        ):
            action = menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(state == self.robot.state)
            action.triggered.connect(lambda checked=False, s=state: self.pose(s))
        menu.exec(
            self.course_button.mapToGlobal(self.course_button.rect().topLeft())
            - QPoint(0, menu.sizeHint().height())
        )
        menu.deleteLater()

    def switch(self, editing):
        self.panel.setVisible(editing)
        self.home.setVisible(not editing)
        self.caption.setVisible(not editing)
        size = 16 if editing else min(34, self.width() // 17)
        self.status.setStyleSheet(f"font-size:{round(size*self.factor)}px; font-weight:600")
        self.pose(
            "curious" if editing else "ready", "Редактирование" if editing else None
        )
        (self.editor if editing else self.course_button).setFocus()
        self.update()

    def show_panel(self, live=False, help_text=None):
        self.cancel_voice()
        self.speech.stop()
        panel = Panel(self, live, help_text)
        run_window(panel, self)
        panel.deleteLater()

    def mission(self):
        self.cancel_voice()
        self.speech.stop()
        self.greeting.stop()
        self.robot.animate(False)
        dialog = Mission(self)
        run_window(dialog, self)
        self.speech.stop()
        dialog.deleteLater()
        self.robot.animate(self.motion.isChecked())
        if dialog.course_requested:
            self.study()

    def study(self, mode="continue"):
        self.cancel_voice()
        self.speech.stop()
        self.greeting.stop()
        self.robot.animate(False)
        dialog = Study(self, mode)
        if mode == "continue":
            dialog.show_map()
        run_window(dialog, self)
        dialog.deleteLater()
        self.robot.animate(self.motion.isChecked())

    def welcome(self):
        if self.preferences.contains("draft/source"):
            self.restore_draft()
            return
        if not self.preferences.value("academy/seen", False, type=bool):
            self.academy()

    def academy(self):
        self.cancel_voice()
        self.speech.stop()
        self.greeting.stop()
        self.idle.stop()
        dialog = Academy(self)
        QTimer.singleShot(0, dialog.repeat)
        run_window(dialog, self)
        course_requested = dialog.course_requested
        dialog.deleteLater()
        if course_requested:
            self.study()
        if self.panel.isHidden():
            self.pose("ready")

    def voice_help(self):
        self.show_panel(help_text=self.help_text)

    def text_size(self):
        base = 21 if self.large.isChecked() else 15
        return max(15, min(60, round(base*getattr(self, "factor", 1)) + 3*self.preferences.value("zoom", 0, type=int)))

    def zoom(self, delta):
        base = 21 if self.large.isChecked() else 15
        base = round(base * self.factor)
        offset = (self.text_size() - base) // 3
        self.preferences.setValue("zoom", max(-2, min(15, offset + delta)) if delta else 0)
        self.apply_access()

    def expand(self):
        if self.width() < self.screen().availableGeometry().width():
            size = self.screen().availableGeometry().size()
            self.setFixedSize(size)
        else:
            side = side_for(self.screen().availableGeometry())
            self.setFixedSize(side, side)
        self.move(self.screen().availableGeometry().center() - self.rect().center())

    def profile(self, name):
        self.large.setChecked(name == "large")
        self.contrast.setChecked(name == "large")
        self.motion.setChecked(name == "default")
        self.auto.setChecked(name == "voice")
        self.narrate.setChecked(name != "reader")
        self.silent.setChecked(name == "reader")
        self.zoom(0)
        if name == "voice":
            self.say("Голос включён. Контрол Т открывает курс. Эф один – справка.")

    def toggle_silence(self):
        self.silent.toggle()
        self.pose("ready", "Без речи" if self.silent.isChecked() else "Речь включена")

    def voice_settings(self):
        from nesty.audio.voices_ui import VoiceSettings
        dialog = VoiceSettings(self)
        run_window(dialog, self)
        dialog.deleteLater()

    def voice_install_error(self, error):
        if self.installation:
            self.voice_installed(1)

    def voice_installed(self, code):
        from nesty.audio.voices_ui import VoiceSettings
        if not self.installation:
            return
        self.installation.deleteLater()
        self.installation = None
        voice = self.installing_voice
        success = code == 0 and available(voice)
        name = VOICES[voice]
        message = (f"Голос установлен. Выберите «{name} · Piper» в списке." if success
                   else "Проверьте интернет и установку Python 3.12.")
        self.sync_voices()
        for dialog in self.findChildren(VoiceSettings):
            dialog.reload()
            dialog.status.setText(message)
        QMessageBox.information(self, "Голос " + name, message)

    def sync_voices(self):
        selected = self.speech.selected_voice()
        for key, action in self.voice_actions.items():
            action.setChecked(key == selected)

    def voice_choice(self, key, enabled):
        if enabled and not available(key):
            self.sync_voices()
            self.voice_settings()
            return
        self.speech.choose("@" + key if enabled else self.preferences.value("tts/name", "", type=str))
        self.sync_voices()
        if enabled:
            self.say(f"Привет! Я {VOICES[key]}. Давайте учиться вместе.")

    def fallback(self, reason="Piper недоступен"):
        from nesty.core.diagnostics import event
        event("voice-output")
        self.sync_voices()
        self.pose("error", reason + ". Системный голос")

    def draft_option(self, enabled):
        if enabled:
            self.save_draft()
        else:
            self.clear_draft()

    def recolor_buttons(self):
        for control in self.findChildren(QPushButton):
            symbol = control.property("iconName")
            if not symbol:
                continue
            primary = control.objectName() == "primary"
            ink = self.fg
            if primary:
                ink = "#08232c" if self.theme == "dark" else self.bg
            if control is self.mic and self.listener:
                symbol = "stop"
            control.setIcon(icon(symbol, ink))
            if control.objectName() != "tool":
                side = round(18*self.factor)
                control.setIconSize(QSize(side, side))

    def apply_access(self):
        size = self.text_size()
        colors = "color:white; background:black; border:2px solid white;" if self.contrast.isChecked() else ""
        if getattr(self, "theme", "dark") != "dark" and not self.contrast.isChecked():
            colors = self.field_colors()
        for field in (self.editor, self.output):
            field.setStyleSheet(f"QPlainTextEdit {{font-size:{size}px; {colors}}}"
                                f"QPlainTextEdit[keyboardFocus=true]:focus {{border:2px solid {self.field_focus()};}}")
        self.speech.configure()
        if hasattr(self, "caption"):
            self.caption.setStyleSheet(f"font-size:{round((16 if self.large.isChecked() else 13)*getattr(self, 'factor', 1))}px")
            self.caption.setText("Ctrl+T · Курс   F1 · Справка" if self.large.isChecked() or self.width() < 350*getattr(self, "factor", 1)
                                 else "Ctrl+T · Курс   F1 · Справка   F2 · Настройки")

    def set_python(self, enabled):
        self.python_mode = enabled
        self.editor.setAccessibleName("Редактор Python" if enabled else "Редактор NLang")
        self.debugger = None
        self.update_title()

    def new_python(self):
        if self.confirm_changes():
            self.load_program(None, "s = 0\nfor i in range(10):\n    s += i\nprint(s)", True)

    def dictate(self, replace=False):
        self.replace_line = replace
        self.switch(True)
        self.toggle_voice("dictate")

    def confirm_line(self, line):
        self.switch(True)
        box = QMessageBox(self)
        if self.python_mode:
            try:
                line = python_phrase(line, self.editor.textCursor().block().text())
            except ValueError as exc:
                self.report_error(str(exc))
                return
        box.setWindowTitle("Диктовка Python" if self.python_mode else "Диктовка NLang")
        box.setTextFormat(Qt.TextFormat.PlainText)
        prompt = "Заменить текущую строку?" if self.replace_line else "Вставить после текущей строки?"
        box.setText(prompt + "\n" + line)
        role = QMessageBox.ButtonRole
        yes = box.addButton("Вставить", role.AcceptRole)
        cancel = box.addButton("Отмена", role.RejectRole)
        box.setDefaultButton(yes)
        box.setEscapeButton(cancel)
        repeat = QShortcut(QKeySequence("F6"), box, activated=lambda: self.say(spoken_code(line)))
        hint = "F6 – прочитать строку. Enter – вставить. Esc – отменить."
        if re.search(r" [+-]=? ", line):
            def flip():
                nonlocal line
                line = re.sub(r"(?<= )[+-](?==? )", lambda m: "-" if m[0] == "+" else "+", line, count=1)
                box.setText(prompt + "\n" + line)
                self.say(spoken_code(line))

            QShortcut(QKeySequence("F3"), box, activated=flip)
            hint = "F3 – поменять плюс и минус. " + hint
        box.setInformativeText(hint)
        if self.auto.isChecked():
            self.say(spoken_code(line))
        box.exec()
        if box.clickedButton() is not yes:
            return
        cursor = self.editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        if self.replace_line or (self.python_mode and not cursor.block().text().strip()):
            cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock, QTextCursor.MoveMode.KeepAnchor)
            cursor.insertText(line)
        else:
            cursor.insertText(("\n" if cursor.block().text() else "") + line)
        self.replace_line = False
        self.editor.setTextCursor(cursor)
        self.editor.setFocus()

    def reset_debug(self):
        self.switch(True)
        self.edited()
        self.pose("ready", "Отладка сброшена")

    def focus_result(self):
        self.switch(True)
        self.output.setFocus()

    def show_info(self, message):
        self.output.setPlainText(message)
        self.focus_result()
        if self.auto.isChecked():
            self.say(message)

    def structure(self):
        try:
            self.show_info(describe(self.editor.toPlainText(), self.python_mode,
                                    self.editor.textCursor().blockNumber() + 1))
        except ValueError as exc:
            self.report_error(str(exc))

    def to_python(self):
        if self.python_mode:
            self.show_info("Уже открыт Python")
            return
        try:
            target = translate(self.editor.toPlainText())
        except ValueError as exc:
            self.show_info(str(exc))
            return
        if QMessageBox.question(self, "Перевод в учебный Python",
                                "Открыть перевод в новом документе? Вместо end используются отступы. "
                                "Комментарии не переносятся. Деление округляется вниз.") == QMessageBox.StandardButton.Yes and self.confirm_changes():
            self.load_program(None, target, True)
            self.editor.document().setModified(True)

    def timeline(self):
        self.show_info(self.debugger.history() if self.debugger else "Начните отладку клавишей F7.")

    def backward(self):
        self.step(-1)

    def step(self, offset=1):
        offset = -1 if offset == -1 else 1
        if self.panel.isHidden():
            self.switch(True)
        source = self.editor.toPlainText()
        if self.debugger is None:
            self.clear_rating()
            self.jump.hide()
            self.error_line = None
            self.result_title.show()
            self.output.clear()
            self.debugger = Replay(source, self.python_mode)
        try:
            number, variables, output, detail, changes = self.debugger.move(offset)
        except IndexError as exc:
            self.show_info(str(exc))
            return
        except StopIteration:
            self.pose("happy", "Выполнено")
            if not self.output.toPlainText().endswith("Alt+F7 – шаг назад."):
                self.output.appendPlainText("Программа завершена. Alt+F7 – шаг назад.")
            if self.auto.isChecked():
                self.say("Программа завершена")
            return
        except ValueError as exc:
            self.report_error(str(exc))
            return
        self.error_line = None
        self.jump.hide()
        self.result_title.show()
        self.clear_rating()
        if self.tones.isChecked():
            self.tone.play(detail, changes)
        delta = ". ".join(change_text(*c) for c in changes)
        detail = ". ".join(s for s in (detail, delta) if s)
        if offset < 0:
            detail = "Шаг назад. " + detail
        block = self.editor.document().findBlockByNumber(number - 1)
        cursor = QTextCursor(block)
        cursor.select(QTextCursor.SelectionType.LineUnderCursor)
        self.editor.setTextCursor(cursor)
        self.editor.centerCursor()
        self.editor.setFocus()
        values = ", ".join(f"{key} = {value}" for key, value in variables.items())
        parts = [f"Строка {number}. {block.text().strip()}", detail, values]
        if output:
            parts.append("Вывод: " + "\n".join(output))
        self.output.setPlainText("\n".join(part for part in parts if part))
        self.pose("curious", f"Шаг · строка {number}")
        if self.auto.isChecked():
            selected = parts[:2] if self.brief.isChecked() else parts[:3]
            self.say(spoken_code(". ".join(part for part in selected if part)) +
                     (". Вывод " + output[-1] if output and block.text().strip().startswith("print") else ""))

    def report_error(self, result):
        self.pose("error")
        match = re.match(r"Строка (\d+):", result)
        if match:
            self.error_line = int(match[1])
            self.jump.setText(f"Строка {self.error_line} · F4")
            self.result_title.hide()
            self.jump.show()
        result += "\n" + hint(result)
        if self.learn.isChecked():
            self.pending = self.agent.choose()
            result += "\n" + [
                "Проверь указанную строку.",
                "Проверь имена переменных и синтаксис.",
                "Пример: x = 5, затем print(x)." if self.python_mode else "Пример: set x to 5, затем print x.",
            ][self.pending]
            for b in self.feedback:
                b.show()
        self.output.setPlainText(result)
        self.output.setFocus()
        if self.auto.isChecked():
            self.say(result)

    def toggle_voice(self, mode="command", target=None):
        if self.listener is not None:
            self.cancel_voice()
            return
        self.speech.stop()
        self.voice_cancelled = False
        self.voice_generation = self.speech.generation
        self.listener = Listener(self)
        self.target_window = target
        self.listener.mode = mode if mode in ("dictate", "wake", "context") else "command"
        self.listener.listening.connect(self.voice_ready)
        self.listener.finished.connect(self.voice_finished)
        self.mic.setIcon(icon("stop", self.fg))
        self.mic.setToolTip("Отменить · F8 или Esc")
        self.mic.setAccessibleName("Отменить прослушивание, F8")
        self.pose("thinking", "Подготовка…")
        self.listener.start()

    def voice_ready(self):
        if self.listener is not None and not self.voice_cancelled:
            if self.listener.mode == "wake":
                self.pose("curious", "Микрофон · жду «Нести»")
                return
            self.pose("curious", "Слушаю…")
            QApplication.beep()

    def cancel_voice(self):
        if self.listener is not None:
            self.voice_cancelled = True
            self.listener.requestInterruption()
            self.pose("ready", "Отменено")

    def voice_finished(self):
        worker = self.listener
        self.listener = None
        worker.deleteLater()
        self.mic.setIcon(icon("mic", self.fg))
        self.mic.setToolTip("Голосовая команда · F8. Справка · F1")
        self.mic.setAccessibleName("Голосовая команда, F8")
        target, self.target_window = self.target_window, None
        if worker.mode != "wake":
            QApplication.beep()
        if (not self.voice_cancelled and self.voice_generation == self.speech.generation
                and (target is None or QApplication.activeWindow() is target) and (target or self).isActiveWindow()):
            self.pose("ready", "Готово")
            self.dispatch(worker, target)

    def confirm_action(self, action, phrase):
        question = {"run": "Запустить программу?", "new": "Создать новую программу?",
                    "reset": "Сбросить отладку?", "delete": "Удалить строку?", "undo": "Отменить правку?"}[action]
        box = QMessageBox(self)
        box.setWindowTitle("Голосовая команда")
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(f"Вы сказали «{phrase}». {question}")
        role = QMessageBox.ButtonRole
        yes = box.addButton("Да", role.AcceptRole)
        cancel = box.addButton("Отмена", role.RejectRole)
        box.setDefaultButton(yes)
        box.setEscapeButton(cancel)
        if self.auto.isChecked():
            self.say(question + " Энтер для подтверждения. Эскейп для отмены.")
        box.exec()
        return box.clickedButton() is yes

    def voice_action(self, action):
        if self.extra_command(action):
            return
        if action in ("next", "previous"):
            if self.panel.isHidden():
                self.switch(True)
            cursor = self.editor.textCursor()
            op = QTextCursor.MoveOperation
            if cursor.movePosition(op.NextBlock if action == "next" else op.PreviousBlock):
                self.editor.setTextCursor(cursor)
                self.editor.setFocus()
                self.read_line()
            else:
                self.say("Конец программы" if action == "next" else "Начало программы")
            return
        if action == "error" and self.error_line is None:
            self.pose("ready", "Нет строки ошибки")
            self.say("Нет строки ошибки")
            return
        {
            "study": self.study,
            "practice": lambda: self.study("type"),
            "map": self.structure,
            "backward": self.backward,
            "history": self.timeline,
            "step": self.step,
            "reset": self.reset_debug,
            "new": self.new_file,
            "editor": lambda: self.switch(True),
            "home": lambda: self.switch(False),
            "run": self.execute,
            "code": self.read_code,
            "line": self.read_line,
            "result": self.read_result,
            "error": self.go_to_error,
        }[action]()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.cancel_voice()

    def escape(self):
        if self.listener is not None:
            self.wake.setChecked(False)
            self.cancel_voice()
            return
        if not self.panel.isHidden():
            self.switch(False)
        else:
            self.pose("ready")

    def pose(self, state, text=None):
        self.greeting.stop()
        self.idle.stop()
        if self.panel.isHidden() and state != "sleep":
            self.idle.start()
        self.robot.pose(state)
        self.status.setText(text or MOODS[state])

    def edited(self):
        if self.editor.document().isModified():
            self.record_edit()
        if self.recovery.isChecked():
            self.backup.start()
        self.debugger = None
        self.output.clear()
        self.error_line = None
        self.jump.hide()
        self.result_title.show()
        self.clear_rating()
        self.pose("curious", "Редактирование")

    def voice_error(self, *args):
        if self.speech.try_backup():
            return
        self.pose("error", "Озвучивание недоступно")

    def say(self, text):
        if self.silent.isChecked():
            return
        if self.speech.state() == QTextToSpeech.State.Error:
            self.speech.last = text
            self.speech.retried = False
            self.voice_error()
            return
        self.speech.say(text)

    def read_code(self):
        self.say(narrate_source(self.editor.toPlainText()) or "Редактор пуст")

    def read_result(self):
        self.say(self.output.toPlainText() or "Нет результата")

    def clear_rating(self):
        self.pending = None
        for b in self.feedback:
            b.hide()

    def rate(self, reward):
        if self.pending is not None and self.learn.isChecked():
            self.agent.update(self.pending, reward)
            self.pose("happy", "Оценка учтена")
            self.clear_rating()
            self.editor.setFocus()

    def execute(self):
        self.debugger = None
        if self.panel.isHidden():
            self.switch(True)
        self.clear_rating()
        self.output.clear()
        self.error_line = None
        self.jump.hide()
        self.result_title.show()
        self.pose("thinking")
        self.robot.repaint()
        try:
            result = run(self.editor.toPlainText(), self.python_mode) or "Нет вывода"
            self.pose("happy", "Выполнено")
        except ValueError as exc:
            self.report_error(str(exc))
            return
        self.output.setPlainText(result)
        self.output.setFocus()
        if self.auto.isChecked():
            self.say(result)

    def resizeEvent(self, event):
        side = event.size().width()
        margin = min(36, max(14, side // 21))
        self.layout().setContentsMargins(margin, margin // 2, margin, margin)
        self.home.layout().setContentsMargins(0, 0, 0, 0)
        for b in (self.course_button, self.open_editor):
            b.setFixedHeight(max(44, min(70, side // 12)))
        super().resizeEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.robot.state == "sleep":
                self.pose("ready")
            self.windowHandle().startSystemMove()

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            side = self.width()
            bg = QRadialGradient(side * 0.5, side * 0.4, side * 0.56)
            bg.setColorAt(0, QColor("#203f54"))
            bg.setColorAt(0.62, QColor("#142237"))
            bg.setColorAt(1, QColor("#0e1625"))
            p.setBrush(bg if self.theme == "dark" else QColor(self.bg))
            p.setPen(QPen(QColor("#34455c"), 1))
            p.drawRoundedRect(
                QRectF(0.5, 0.5, side - 1, self.height() - 1), min(30, side * 0.055), min(30, side * 0.055)
            )
            if self.panel.isHidden():
                for x, y, r in [
                    (0.22, 0.25, 3),
                    (0.77, 0.51, 4),
                    (0.16, 0.48, 1),
                    (0.82, 0.31, 1),
                    (0.79, 0.19, 1),
                    (0.29, 0.57, 1),
                    (0.87, 0.43, 1),
                    (0.14, 0.37, 1),
                ]:
                    p.setPen(
                        QPen(
                            QColor("#72b3c2"),
                            1.6,
                            Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap,
                        )
                    )
                    x, y = x * side, y * side
                    p.drawLine(QPointF(x - r, y), QPointF(x + r, y))
                    p.drawLine(QPointF(x, y - r), QPointF(x, y + r))


def launch():
    if "--check-voice" in sys.argv:
        import sounddevice
        from nesty.audio.voice import decoder
        import pypdf
        import defusedxml.ElementTree
        for mode in ("command", "dictate", "captions", "wake", "context"):
            decoder(16000, mode)
        from nesty.academy.curriculum import CATALOG as COURSE
        if not all(t.assess(t.solution.split("|")[0])[0] for t in COURSE):
            sys.exit(1)
        if run("x = 5\nprint(x)", True) != "5":
            sys.exit(1)
        sys.exit(0)
    app = QApplication(sys.argv)
    app.setApplicationName("Nesty")
    app.setOrganizationName("NESTIMS")
    from nesty.core.diagnostics import configure
    configure()
    if "--check-ui" in sys.argv:
        from nesty.academy.curriculum import Progress
        prefs = QSettings("NESTIMS", "Nesty")
        # Exercise the installed UI on an isolated copy. Running this diagnostic
        # on a real account must never change its preferences or erase drafts.
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as test_dir:
            snapshot = QSettings(test_dir + "/test.ini", QSettings.Format.IniFormat)
            for key in ("study/io-0", "answers/io-1", "draft/source"):
                if prefs.contains(key):
                    snapshot.setValue(key, prefs.value(key))
            snapshot.setValue("silent", True)
            snapshot.setValue("course/last", "io-1")
            instance = Window(snapshot)
            instance.show()
            course = Study(instance)
            course.show()
            app.processEvents()
            ok = (not instance.windowIcon().isNull() and
                  Progress(snapshot).state(course.group[0])[4] == 735000 and
                  course.entry.toPlainText() == "черновик" and
                  snapshot.value("draft/source") == "print 42")
            course.reject()
            instance.close()
        sys.exit(0 if ok else 1)
    window = Window()
    window.show()
    QTimer.singleShot(0, window.welcome)
    sys.exit(app.exec())
