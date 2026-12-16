from pathlib import Path
from zipfile import ZipFile

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import (QApplication, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QPlainTextEdit, QFileDialog, QMessageBox)

from nesty.audio.voice import Listener
from nesty.core.documents import Navigation, docx_lines, markdown_tables


def read_document(path, ocr=None):
    if path.stat().st_size > 16_000_000:
        raise ValueError("Размер документа больше 16 МБ")
    ext = path.suffix.lower()
    if ext == ".docx":
        from defusedxml.ElementTree import fromstring
        with ZipFile(path) as archive:
            part = archive.getinfo("word/document.xml")
            if part.file_size > 10_000_000:
                raise ValueError("Слишком большой текст DOCX")
            doc = fromstring(archive.read(part))
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        text = "\n".join(docx_lines(doc, ns))
    elif ext == ".pdf":
        from pypdf import PdfReader
        pdf = PdfReader(path)
        if pdf.is_encrypted or len(pdf.pages) > 100:
            raise ValueError("Нужен PDF без пароля, до 100 страниц")
        parts = []
        size = 0
        for number, page in enumerate(pdf.pages, 1):
            chunk = page.extract_text() or ""
            if not chunk.strip() and ocr:
                chunk = ocr.page_text(path, number)
            size += len(chunk)
            if size > 300000:
                raise ValueError("Документ длиннее 300 000 символов")
            parts.append(chunk)
        if not any(p.strip() for p in parts):
            raise ValueError("Нет текстового слоя. Нужен модуль распознавания.")
        text = "\n".join(f"Страница {i}\n{p}" for i, p in enumerate(parts, 1))
    else:
        text = path.read_text(encoding="utf-8-sig")
    if ext == ".md" and len(text) <= 300000:
        text = "\n".join(markdown_tables(text))
    if len(text) > 300000:
        raise ValueError("Документ длиннее 300 000 символов")
    if not text.strip():
        raise ValueError("Нет текстового слоя. Сканирование не поддерживается.")
    return text


class Reader(QThread):
    loaded = Signal(str)
    failed = Signal(str)

    def run(self):
        try:
            self.loaded.emit(read_document(self.path))
        except ValueError as exc:
            self.failed.emit(str(exc))
        except Exception:
            self.failed.emit("Не удалось прочитать файл. Проверьте формат.")


class Panel(Navigation, QDialog):
    def __init__(self, owner, live=False, help_text=None):
        super().__init__(owner)
        self.owner = owner
        self.live = live
        self.help_mode = bool(help_text)
        self.worker = None
        self.setWindowTitle("Субтитры" if live else "Справка" if help_text else "Чтение документов")
        self.setStyleSheet(f"QDialog {{background:{owner.bg}; color:{owner.fg};}}")
        self.resize(580, 420)
        layout = QVBoxLayout(self)
        self.status = QLabel("Микрофон выключен" if live else self.windowTitle())
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setTabChangesFocus(True)
        self.text.setAccessibleName(self.windowTitle())
        for key, delta in [("Ctrl+=", 1), ("Ctrl++", 1), ("Ctrl+-", -1), ("Ctrl+0", 0)]:
            QShortcut(QKeySequence(key), self, activated=lambda d=delta: self.scale(d))
        QShortcut(QKeySequence("Ctrl+Shift+M"), self, activated=owner.toggle_silence)
        self.scale(None)
        layout.addWidget(self.text)
        self.partial = QLabel()
        self.partial.setWordWrap(True)
        self.partial.setStyleSheet("color:"+owner.fg+"; font-size:19px")
        layout.addWidget(self.partial)
        self.buttons = QHBoxLayout()
        layout.addLayout(self.buttons)
        if live:
            self.text.setMaximumBlockCount(1000)
            self.toggle = self.add("Начать", "F8", self.listen)
            self.add("Сохранить", "Ctrl+S", self.save)
        else:
            if help_text:
                self.text.setPlainText(help_text)
            else:
                self.navigation()
                self.open_button = self.add("Открыть", "Ctrl+O", self.open_document)
            self.add("Читать", "Ctrl+L", self.read)
            self.add("Стоп", "Ctrl+Shift+S", owner.speech.stop)
        self.add("Закрыть", "Esc", self.reject)
        self.text.setFocus()

    def scale(self, delta):
        if delta is not None:
            self.owner.zoom(delta)
        self.text.setStyleSheet(f"font-size:{self.owner.text_size()}px; {self.owner.field_colors()}")

    def add(self, label, key, action):
        button = QPushButton(f"{label} · {key}")
        button.setAutoDefault(False)
        button.clicked.connect(action)
        self.buttons.addWidget(button)
        QShortcut(QKeySequence(key), self, activated=action)
        return button

    def read(self):
        cursor = self.text.textCursor()
        if not cursor.hasSelection():
            cursor.movePosition(cursor.MoveOperation.End, cursor.MoveMode.KeepAnchor)
        self.owner.say(cursor.selectedText().replace("\u2029", "\n") or "Нет текста")

    def open_document(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите документ", "",
                                              "Документы (*.pdf *.docx *.txt *.md)")
        self.start_read(path)

    def start_read(self, path):
        if not path or self.worker:
            return
        self.owner.speech.stop()
        self.remember()
        self.current = None
        self.marks = []
        self.pending_path = str(path)
        self.status.setText("Загрузка…")
        self.open_button.setEnabled(False)
        self.text.clear()
        self.worker = Reader(self)
        self.worker.path = Path(path)
        self.worker.loaded.connect(self.loaded)
        self.worker.failed.connect(self.status.setText)
        self.worker.finished.connect(self.finished_work)
        self.worker.start()

    def loaded(self, text):
        if self.worker and self.worker.isInterruptionRequested():
            return
        self.status.setText("Выделите фрагмент или нажмите Ctrl+L для чтения текста")
        self.text.setPlainText(text)
        self.resume()
        self.text.setFocus()

    def listen(self):
        if self.worker:
            self.worker.requestInterruption()
            self.toggle.setEnabled(False)
            return
        self.owner.speech.stop()
        self.worker = Listener(self)
        self.worker.mode = "captions"
        self.worker.listening.connect(self.started)
        self.worker.caption.connect(self.receive)
        self.worker.finished.connect(self.finished_work)
        self.status.setText("Подготовка…")
        self.toggle.setText("Остановить · F8")
        self.worker.start()

    def started(self):
        QApplication.beep()
        self.status.setText("Микрофон включён · последние 1000 фраз")

    def receive(self, text, final):
        self.partial.setText("" if final else text)
        if final and text:
            self.text.appendPlainText(text)

    def finished_work(self):
        if self.live:
            QApplication.beep()
            self.status.setText(self.worker.message)
            self.toggle.setText("Начать · F8")
            self.toggle.setEnabled(True)
        else:
            self.open_button.setEnabled(True)
        self.worker.deleteLater()
        self.worker = None

    def save(self):
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить субтитры", "Субтитры.txt", "Текст (*.txt)")
        if path:
            try:
                Path(path).write_text(self.text.toPlainText(), encoding="utf-8")
            except OSError as exc:
                QMessageBox.warning(self, "Ошибка записи", str(exc))

    def done(self, result):
        if not self.live and not self.help_mode:
            self.remember()
        self.owner.speech.stop()
        if self.worker:
            self.worker.requestInterruption()
            self.owner.cancel_background(self.worker)
        super().done(result)
