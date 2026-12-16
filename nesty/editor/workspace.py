"""Document switching, editor shortcuts and crash recovery for the Qt workspace."""
from dataclasses import dataclass, field
from collections import deque
import json
import re
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut, QTextCursor, QTextDocument
from PySide6.QtWidgets import QPlainTextDocumentLayout, QInputDialog, QMessageBox, QPlainTextEdit


@dataclass
class Buffer:
    document: QTextDocument
    path: object = None
    python: bool = False
    position: int = 0
    edits: deque = field(default_factory=lambda: deque(maxlen=50))


class CodeField(QPlainTextEdit):
    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            cur = self.textCursor()
            prefix = cur.block().text()[:cur.positionInBlock()]
            pad = re.match(r"[ \t]*", prefix)[0]
            text = prefix.strip()
            if text.endswith(":") or re.match(r"^(repeat |while |if |else$)", text):
                pad += "    "
            cur.insertText("\n" + pad)
            self.setTextCursor(cur)
            return
        super().keyPressEvent(event)


class Workspace:
    def init_workspace(self, menu):
        doc = self.editor.document()
        doc.setParent(self)
        self.pages = [Buffer(doc)]
        self.page = 0
        self.replace_line = False
        for label, key, fn in [
            ("Новая вкладка", "Ctrl+Alt+N", self.add_page),
            ("Следующая вкладка", "Ctrl+Tab", lambda: self.activate_page(self.page + 1)),
            ("Предыдущая вкладка", "Ctrl+Shift+Tab", lambda: self.activate_page(self.page - 1)),
            ("Закрыть вкладку", "Ctrl+W", self.close_page),
            ("Удалить строку", "Ctrl+Shift+K", lambda: self.line_action("delete")),
            ("Дублировать строку", "Ctrl+Alt+D", lambda: self.line_action("copy")),
            ("Строку выше", "Alt+Up", lambda: self.line_action("up")),
            ("Строку ниже", "Alt+Down", lambda: self.line_action("down")),
            ("Заменить строку голосом", "Shift+F9", self.dictate_replace),
            ("Следующий блок", "Alt+Right", lambda: self.block_jump(1)),
            ("Предыдущий блок", "Alt+Left", lambda: self.block_jump(-1)),
            ("Найти переменную", "Ctrl+F", self.find_name),
            ("История переменной", "Ctrl+Alt+H", self.variable_history),
            ("История правок", "Ctrl+Alt+Z", self.edit_history),
            ("Вернуть изменение", "Ctrl+Shift+Z", self.editor.redo),
        ]:
            menu.addAction(label + "\t" + key, lambda checked=False, func=fn: func())
            QShortcut(QKeySequence(key), self, activated=fn)

    def capture(self):
        self.pages[self.page] = Buffer(self.editor.document(), self.path, self.python_mode,
                                       self.editor.textCursor().position(), self.pages[self.page].edits)

    def record_edit(self):
        page = self.pages[self.page]
        count = self.editor.document().characterCount()
        if page.document is self.editor.document() and count <= 50001:
            source = self.editor.toPlainText()
            if not page.edits or page.edits[-1] != source:
                page.edits.append(source)

    def edit_history(self):
        revisions = list(reversed(self.pages[self.page].edits))
        if not revisions:
            self.show_info("В этой вкладке нет сохранённых правок.")
            return
        names = [f"{i+1}. {len(source)} символов. {source[-65:]}" for i, source in enumerate(revisions)]
        name, ok = QInputDialog.getItem(self, "История правок", "Восстановить версию в новой вкладке", names, 0, False)
        if ok:
            python = self.python_mode
            self.add_page()
            self.load_program(None, revisions[names.index(name)], python)
            self.editor.document().setModified(True)
            self.save_draft()

    def activate_page(self, index):
        self.capture()
        self.page = index % len(self.pages)
        self.display_page()

    def display_page(self):
        item = self.pages[self.page]
        self.path = item.path
        self.editor.setDocument(item.document)
        self.set_python(item.python)
        self.edited()
        cursor = self.editor.textCursor()
        cursor.setPosition(min(item.position, item.document.characterCount()-1))
        self.editor.setTextCursor(cursor)
        self.switch(True)
        message = f"Вкладка {self.page+1} из {len(self.pages)}"
        self.pose("ready", message)
        if self.auto.isChecked():
            self.say(message + ". " + self.windowTitle())

    def add_page(self):
        doc = QTextDocument(self)
        doc.setDocumentLayout(QPlainTextDocumentLayout(doc))
        doc.modificationChanged.connect(self.update_title)
        self.pages.append(Buffer(doc))
        self.activate_page(len(self.pages)-1)

    def close_page(self):
        if not self.confirm_changes():
            return
        if len(self.pages) == 1:
            self.load_program(None, "")
        else:
            old = self.pages.pop(self.page)
            self.page %= len(self.pages)
            self.display_page()
            old.document.deleteLater()
        self.save_draft()

    def confirm_all(self):
        self.capture()
        for i, item in enumerate(self.pages):
            if item.document.isModified():
                if i != self.page:
                    self.activate_page(i)
                if not self.confirm_changes():
                    return False
        return True

    def forget_pages(self):
        for item in self.pages:
            if item.document != self.editor.document():
                item.document.deleteLater()
        self.pages = [Buffer(self.editor.document())]
        self.page = 0
        self.load_program(None, "")

    def line_action(self, action):
        self.switch(True)
        lines = self.editor.toPlainText().split("\n")
        cur = self.editor.textCursor()
        i = cur.blockNumber()
        target = i
        if action == "delete":
            lines.pop(i)
        elif action == "copy":
            lines.insert(i+1, lines[i])
            target += 1
        else:
            target += -1 if action == "up" else 1
            if not 0 <= target < len(lines):
                self.pose("ready", "Граница программы")
                return
            lines[i], lines[target] = lines[target], lines[i]
        cur.select(QTextCursor.SelectionType.Document)
        cur.insertText("\n".join(lines))
        self.goto(min(target, max(0, len(lines)-1)))

    def goto(self, index):
        block = self.editor.document().findBlockByNumber(index)
        if not block.isValid():
            self.show_info("Такой строки нет.")
            return False
        self.switch(True)
        self.editor.setTextCursor(QTextCursor(block))
        self.editor.centerCursor()
        if self.auto.isChecked():
            self.read_line()
        return True

    def block_jump(self, direction):
        lines = self.editor.toPlainText().splitlines()
        start = self.editor.textCursor().blockNumber()
        for index in range(start+direction, len(lines) if direction > 0 else -1, direction):
            if re.match(r"\s*(if|while|for|repeat|else)\b", lines[index]):
                return self.goto(index)
        self.show_info("В этом направлении больше нет блоков.")

    def find_name(self, name=None):
        if not name:
            name, ok = QInputDialog.getText(self, "Использование переменной", "Имя переменной")
            if not ok or not name.strip():
                return
        name = name.strip()
        pattern = re.compile(r"\b" + re.escape(name) + r"\b")
        matches = [i for i, s in enumerate(self.editor.toPlainText().splitlines())
                   if pattern.search(re.sub(r"""'[^']*'|"[^"]*"|#.*""", "", s))]
        if not matches:
            self.show_info("Переменная не найдена")
            return
        self.goto(matches[0])
        text = f"{name}. Строки " + ", ".join(str(i+1) for i in matches)
        self.output.setPlainText(text)
        if self.auto.isChecked():
            self.say(text)

    def variable_history(self):
        name, ok = QInputDialog.getText(self, "История значений", "Имя переменной")
        if ok and name.strip():
            self.show_info(self.debugger.history(name.strip()) if self.debugger else "Сначала нажмите F7.")

    def dictate_replace(self):
        self.dictate(True)

    def save_draft(self):
        if not self.recovery.isChecked():
            self.clear_draft()
            return
        self.capture()
        copies = [[page.python, page.document.toPlainText()] for page in self.pages
                  if page.document.isModified() and page.document.characterCount() <= 50001]
        if not copies:
            self.clear_draft()
            return
        self.preferences.setValue("draft/source", copies[0][1])
        self.preferences.setValue("draft/python", copies[0][0])
        self.preferences.setValue("draft/copies", json.dumps(copies, ensure_ascii=False))
        self.preferences.sync()

    def clear_draft(self):
        self.backup.stop()
        self.preferences.remove("draft")
        self.preferences.sync()

    def restore_draft(self):
        if not self.preferences.contains("draft/source"):
            self.pose("ready", "Нет черновика")
            return
        try:
            copies = json.loads(self.preferences.value("draft/copies", "[]"))
            if not isinstance(copies, list) or not all(isinstance(c, list) and len(c) == 2 and
                    type(c[0]) is bool and isinstance(c[1], str) for c in copies):
                copies = []
        except (ValueError, TypeError):
            copies = []
        if not copies:
            copies = [[self.preferences.value("draft/python", False, type=bool),
                       self.preferences.value("draft/source", "", type=str)]]
        if QMessageBox.question(self, "Черновики", f"Восстановить несохранённые документы ({len(copies)})?") != QMessageBox.StandardButton.Yes:
            self.clear_draft()
            return
        for mode, source in copies:
            if self.editor.document().isModified() or self.path:
                self.add_page()
            self.load_program(None, source, mode)
            self.editor.document().setModified(True)
        self.save_draft()
