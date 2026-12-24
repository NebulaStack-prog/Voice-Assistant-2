"""Keyboard reference, grouped by the window that handles the command."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QShortcut
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QTreeWidget,
                               QTreeWidgetItem, QPushButton, QVBoxLayout)
from nesty.audio.voice import COMMANDS
from nesty.ui.access import RoundedDialog

GROUPS = {
    "Основное": [
        ("Ctrl+T", "Курсы"), ("Ctrl+E", "Редактор / главная"), ("Ctrl+H", "Знакомство"),
        ("F2", "Настройки"), ("F1", "Список команд"), ("Ctrl+F1", "Команды из другого окна"),
        ("Alt+F1", "Где я"), ("Ctrl+Y", "Тренажёр печати"), ("Ctrl+P", "Прогресс"),
        ("Ctrl+Alt+O", "Задание преподавателя"), ("Ctrl+D", "Чтение документов"),
        ("Ctrl+M", "Субтитры"), ("Tab / Shift+Tab", "Следующий / предыдущий элемент"),
        ("Ctrl++ / Ctrl+-", "Размер текста"), ("Ctrl+0", "Сбросить размер текста"),
        ("Esc", "Назад или отмена"),
    ],
    "Речь": [
        ("F8", "Голосовая команда"), ("Shift+F8", "Команда в текущем окне"),
        ("Ctrl+Space", "Пауза / продолжить"), ("Ctrl+Shift+S", "Остановить речь"),
        ("Ctrl+Shift+M", "Включить / выключить речь"), ("Ctrl+Shift+R", "Повторить фразу"),
        ("Alt++ / Alt+-", "Скорость речи"),
    ],
    "Карта": [
        ("Ctrl+U", "Умная практика по информатике"), ("Alt+0", "Открыть панель курсов"), ("← / →", "Перейти к соседнему курсу"),
        ("Enter", "Выбрать курс"), ("Esc", "Закрыть панель без смены курса"), ("Alt+1", "Разделы информатики"),
        ("Alt+2", "Задания раздела"), ("Стрелки", "Перейти к соседнему узлу"),
        ("Home / End", "Первый / последний узел"), ("Enter", "Открыть выбранный узел"),
        ("Ctrl+Enter", "Продолжить обучение"), ("F1", "Озвучить выбранный элемент"),
    ],
    "Задание": [
        ("Ctrl+T", "К карте"), ("F1", "Прочитать условие"), ("F3", "Подсказка"),
        ("F6", "Теория"), ("F8", "Ответ голосом"), ("Ctrl+Enter", "Проверить или продолжить"),
        ("Ctrl+→", "Пропустить задание"), ("Ctrl+E", "Открыть код NLang в редакторе"),
        ("Ctrl+P", "Прогресс"), ("Ctrl+J", "Повторение"), ("Ctrl+K", "Экзамен / курс"),
        ("Ctrl+L", "Прочитать ответ"), ("Ctrl+Shift+L", "Прочитать результат"),
        ("Alt+1", "Раздел"), ("Alt+2", "Задание"), ("Alt+3", "Условие"),
        ("Alt+4", "Поле ответа"), ("Alt+5", "Результат"),
    ],
    "Сервер на телефоне": [
        ("Enter", "Выбрать ответ или подтвердить ввод"), ("F1", "Прочитать урок"),
        ("F3", "Подсказка"), ("Ctrl+T / Esc", "К карте"),
        ("Ctrl+C", "Остановить сервер в последнем уроке"),
    ],
    "Знакомство": [
        ("Enter", "Начать или продолжить"), ("Ctrl+→", "Пропустить урок"),
        ("F1", "Повторить инструкцию"), ("Ctrl+T", "К курсам"),
    ],
    "Справка": [("Ctrl+F", "К поиску"), ("Enter", "К списку / озвучить строку"),
                ("Ctrl+L", "Озвучить выбранную строку")],
    "Редактор": [
        ("Ctrl+R", "Запустить программу"), ("Ctrl+N", "Создать программу"),
        ("Ctrl+O", "Открыть файл"), ("Ctrl+S", "Сохранить"), ("F12", "Сохранить как"),
        ("Ctrl+Alt+N", "Новая вкладка"), ("Ctrl+Tab", "Следующая вкладка"),
        ("Ctrl+Shift+Tab", "Предыдущая вкладка"), ("Ctrl+W", "Закрыть вкладку"),
        ("Ctrl+G", "К строке"), ("F6", "Прочитать строку"), ("Ctrl+L", "Прочитать код"),
        ("Ctrl+Shift+L", "Прочитать результат"), ("Ctrl+J", "К результату"),
        ("F9", "Диктовать строку"), ("Shift+F9", "Заменить строку голосом"),
        ("Ctrl+Z", "Отменить"), ("Ctrl+Shift+Z", "Вернуть изменение"),
        ("Ctrl+Alt+Z", "История правок"), ("Ctrl+Shift+K", "Удалить строку"),
        ("Ctrl+Alt+D", "Дублировать строку"), ("Alt+↑ / Alt+↓", "Переместить строку"),
        ("Alt+← / Alt+→", "Перейти между блоками"), ("Ctrl+F", "Найти переменную"),
        ("Ctrl+I", "Структура программы"), ("F4", "К ошибке"), ("F7", "Шаг вперёд"),
        ("Alt+F7", "Шаг назад"), ("Ctrl+F7", "История выполнения"),
        ("Shift+F7", "Сбросить отладку"), ("Ctrl+Alt+H", "История переменной"),
    ],
    "Документы": [
        ("Ctrl+O", "Открыть документ"), ("Ctrl+L", "Читать с курсора или выделение"),
        ("Ctrl+F", "Найти текст"), ("Alt+↑ / Alt+↓", "Абзацы"),
        ("Ctrl+PgUp / PgDown", "Страницы"), ("Alt+PgUp / PgDown", "Заголовки"),
        ("Ctrl+B", "Поставить / снять закладку"), ("Ctrl+Shift+B", "Закладки"),
        ("Ctrl+H", "Недавние документы"), ("Ctrl+Shift+Delete", "Очистить историю"),
    ],
    "Субтитры": [("F8", "Начать / остановить запись"), ("Ctrl+S", "Сохранить текст")],
    "Голосовые команды": [("F8", phrase) for phrase in COMMANDS
                         if phrase != "открой" and phrase != "тренажер печати"],
    "Диктовка NLang": [("F9", phrase) for phrase in (
        "Создай переменную икс со значением пять", "Повтори пять раз",
        "Прибавь один к икс", "Конец цикла", "Покажи значение переменной икс")],
}


class Shortcuts(RoundedDialog):
    def __init__(self, parent, owner):
        super().__init__(parent)
        self.owner = owner
        self.setWindowTitle("Nesty · Команды")
        self.resize(620, 570)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 14, 20, 18)
        row = QHBoxLayout()
        title = QLabel("Команды")
        title.setStyleSheet("font-weight:700;font-size:21px")
        row.addWidget(title, 1)
        close = QPushButton("×")
        close.setAccessibleName("Закрыть справку")
        close.setAutoDefault(False)
        close.clicked.connect(self.reject)
        row.addWidget(close)
        layout.addLayout(row)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Поиск по клавишам, действию или разделу")
        self.search.setAccessibleName("Поиск команд")
        layout.addWidget(self.search)
        self.items = QTreeWidget()
        self.items.setAccessibleName("Клавиши и действия")
        self.items.setWordWrap(True)
        self.items.setRootIsDecorated(False)
        self.items.setHeaderLabels(["Клавиши", "Действие"])
        self.items.setHeaderHidden(True)
        self.items.setColumnWidth(0, round(165 * owner.factor))
        self.items.setHorizontalScrollMode(QTreeWidget.ScrollMode.ScrollPerPixel)
        self.items.setVerticalScrollMode(QTreeWidget.ScrollMode.ScrollPerPixel)
        layout.addWidget(self.items)
        self.setStyleSheet(f"""
            QDialog, QTreeWidget {{background:{owner.bg};color:{owner.fg};border:none;}}
            QLineEdit {{padding:10px;border:1px solid {owner.fg};border-radius:10px;}}
            QLineEdit:focus {{border:2px solid {owner.focus_color};}}
            QTreeWidget::item {{padding:8px;}}
            QTreeWidget::item:selected {{background:{owner.fg};color:{owner.bg};}}
        """)
        self.search.textChanged.connect(self.filter)
        self.search.returnPressed.connect(self.items.setFocus)
        self.items.itemActivated.connect(self.read)
        QShortcut("Ctrl+L", self, activated=self.read)
        QShortcut("Ctrl+F", self, activated=self.search.setFocus)
        self.filter("")
        self.search.setFocus()

    def read(self, item=None, column=0):
        item = item or self.items.currentItem()
        if item and item.data(0, Qt.ItemDataRole.AccessibleTextRole):
            self.owner.say(item.data(0, Qt.ItemDataRole.AccessibleTextRole))

    def filter(self, text):
        def clean(value):
            return value.casefold().replace("ё", "е").replace(" ", "")

        query = clean(text)
        self.items.clear()
        first = None
        for group, commands in GROUPS.items():
            header = None
            for key, action in commands:
                if not any(query in clean(part) for part in (group, key, action)):
                    continue
                if header is None:
                    header = QTreeWidgetItem(self.items, [group.upper()])
                    header.setFirstColumnSpanned(True)
                    header.setFlags(Qt.ItemFlag.NoItemFlags)
                    font = header.font(0)
                    font.setBold(True)
                    header.setFont(0, font)
                    header.setForeground(0, QColor("#74eade" if self.owner.theme == "dark" else self.owner.fg))
                item = QTreeWidgetItem(self.items, [key, action])
                item.setData(0, Qt.ItemDataRole.AccessibleTextRole, f"{group}. {key}. {action}")
                if first is None:
                    first = item
        if first:
            self.items.setCurrentItem(first)
        else:
            QTreeWidgetItem(self.items, ["Ничего не найдено"]).setFirstColumnSpanned(True)
        self.items.scrollToTop()
