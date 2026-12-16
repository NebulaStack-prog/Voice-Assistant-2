"""Document structure and per-profile bookmarks. No text is persisted here."""
import hashlib
import json
import re
from typing import Protocol
from PySide6.QtGui import QKeySequence, QShortcut, QTextCursor
from PySide6.QtWidgets import QInputDialog


class LocalOCR(Protocol):
    def page_text(self, path, number: int) -> str: ...


def docx_lines(tree, ns):
    def text(node):
        return "".join(t.text or "" for t in node.iter(ns+"t"))
    body = tree.find(ns+"body")
    for item in (body if body is not None else tree):
        if item.tag == ns+"tbl":
            for i, row in enumerate(item.findall(ns+"tr"), 1):
                for j, cell in enumerate(row.findall(ns+"tc"), 1):
                    yield f"Строка {i}, столбец {j}. {text(cell)}"
        elif item.tag == ns+"p":
            style = item.find(ns+"pPr/"+ns+"pStyle")
            heading = style is not None and re.match("heading|заголовок", style.get(ns+"val", ""), re.I)
            yield ("# " if heading else "") + text(item)
            if any(b.get(ns+"type") == "page" for b in item.iter(ns+"br")):
                yield "Разрыв страницы"


def markdown_tables(text):
    row = 0
    for line in text.splitlines():
        if line.strip().startswith("|") and line.count("|") >= 2:
            cells = line.strip().strip("|").split("|")
            if all(re.fullmatch(r"[:\s-]+", c) for c in cells):
                continue
            row += 1
            for col, cell in enumerate(cells, 1):
                yield f"Строка {row}, столбец {col}. {cell.strip()}"
        else:
            row = 0
            yield line


class Navigation:
    def navigation(self):
        self.prefs = self.owner.preferences
        self.current = None
        self.recent = json.loads(self.prefs.value("reader/recent", "[]"))
        self.marks = []
        self.pending_path = None
        for key, fn in [
            ("Ctrl+F", self.search), ("Alt+Up", lambda: self.jump(-1)),
            ("Alt+Down", lambda: self.jump(1)), ("Ctrl+PgUp", lambda: self.jump(-1, "page")),
            ("Ctrl+PgDown", lambda: self.jump(1, "page")), ("Alt+PgUp", lambda: self.jump(-1, "heading")),
            ("Alt+PgDown", lambda: self.jump(1, "heading")), ("Ctrl+B", self.bookmark),
            ("Ctrl+Shift+B", self.choose_mark), ("Ctrl+H", self.history),
            ("Ctrl+Shift+Delete", self.clear_recent)]:
            QShortcut(QKeySequence(key), self, activated=fn)

    def report(self, text):
        self.status.setText(text)
        if self.owner.auto.isChecked():
            self.owner.say(text)

    def remember(self):
        if self.current:
            self.prefs.setValue(self.current + "cursor", self.text.textCursor().position())
            self.prefs.setValue(self.current + "marks", json.dumps(self.marks))
            self.prefs.sync()

    def resume(self):
        path = self.pending_path
        if not path:
            return
        self.current = "reader/doc/" + hashlib.sha256(path.encode()).hexdigest() + "/"
        self.recent = [path] + [p for p in self.recent if p != path][:9]
        self.prefs.setValue("reader/recent", json.dumps(self.recent))
        self.marks = json.loads(self.prefs.value(self.current+"marks", "[]"))
        self.position(self.prefs.value(self.current+"cursor", 0, type=int), False)

    def position(self, pos, announce=True):
        self.owner.speech.stop()
        cursor = self.text.textCursor()
        cursor.setPosition(max(0, min(pos, self.text.document().characterCount()-1)))
        self.text.setTextCursor(cursor)
        self.text.centerCursor()
        self.text.setFocus()
        if announce:
            self.report(f"Абзац {cursor.blockNumber()+1}. " + cursor.block().text()[:250])

    def jump(self, direction, kind="paragraph"):
        cursor = self.text.textCursor()
        lines = self.text.toPlainText().split("\n")
        if kind == "heading":
            options = [i for i, s in enumerate(lines) if re.match(r"^#{1,6}\s|^(глава|раздел)\s", s, re.I)]
        elif kind == "page":
            options = [0] + [i for i, s in enumerate(lines) if i and re.match(r"^(Страница \d+|Разрыв страницы)$", s)]
            if len(options) == 1:
                options = list(range(0, len(lines), max(1, self.text.viewport().height()//self.text.fontMetrics().height())))
        else:
            options = [i for i, line in enumerate(lines) if line.strip()]
        options = [i for i in options if (i - cursor.blockNumber())*direction > 0]
        if options:
            index = min(options) if direction > 0 else max(options)
            self.position(self.text.document().findBlockByNumber(index).position())
        else:
            self.report("Больше переходов в этом направлении нет.")

    def search(self):
        phrase, ok = QInputDialog.getText(self, "Поиск", "Слово или фраза")
        if ok and phrase:
            doc = self.text.document()
            cursor = doc.find(phrase, self.text.textCursor())
            if cursor.isNull():
                cursor = doc.find(phrase, 0)
            if cursor.isNull():
                self.report("Совпадений нет.")
            else:
                self.position(cursor.selectionStart())
                self.text.setTextCursor(cursor)

    def bookmark(self):
        if not self.current:
            return
        point = self.text.textCursor().position()
        if point in self.marks:
            self.marks.remove(point)
            self.report("Закладка удалена.")
        else:
            self.marks.append(point)
            self.report("Закладка добавлена.")
        self.remember()

    def choose_mark(self):
        if not self.marks:
            self.report("В документе пока нет закладок.")
            return
        items = [f"{i}. {self.text.document().findBlock(p).text()[:70]}" for i, p in enumerate(self.marks, 1)]
        choice, ok = QInputDialog.getItem(self, "Закладки", "Выберите место", items, 0, False)
        if ok:
            self.position(self.marks[items.index(choice)])

    def history(self):
        if not self.recent:
            self.report("История пуста.")
            return
        item, ok = QInputDialog.getItem(self, "Недавние документы", "Выберите документ", self.recent, 0, False)
        if ok:
            self.start_read(item)

    def clear_recent(self):
        self.recent = []
        self.prefs.remove("reader/recent")
        self.report("Список недавних документов очищен.")
