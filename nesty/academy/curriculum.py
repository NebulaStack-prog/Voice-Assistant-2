"""Offline curriculum. IDs are stable keys for local progress."""
from dataclasses import dataclass
from datetime import date
import json
import re

from nesty.editor.engine import run, trace
from nesty.academy.modules import extra_tasks
from nesty.academy.answers import judge


@dataclass(frozen=True)
class Task:
    key: str
    unit: str
    topic: str
    lesson: str
    question: str
    solution: str
    hint: str
    kind: str = "short"
    source: str = ""
    python: bool = False
    cases: tuple = ()
    hints: tuple | None = None

    def assess(self, text):
        if not text.strip():
            return False, "Введите ответ."
        if self.kind == "program":
            for value, expected in self.cases:
                try:
                    actual = run(f"x = {value}\n" + text, self.python)
                except ValueError as exc:
                    # The first line is the supplied input.
                    error = re.sub(r"Строка (\d+)", lambda m: f"Строка {int(m[1])-1}", str(exc))
                    return False, error
                if actual.strip() != str(expected):
                    return False, (f"При x = {value} ожидалось {expected}. "
                                   f"Получено {actual[:120] or 'нет вывода'}.")
            return True, "Программа прошла все проверки."
        if self.kind == "type":
            if text == self.solution:
                return True, "Строка совпала полностью."
            i = next((i for i, (a, b) in enumerate(zip(text, self.solution)) if a != b),
                     min(len(text), len(self.solution)))
            return False, f"Первое отличие на позиции {i+1}. Проверьте раскладку, пробелы и регистр."
        verdict = judge(text, self.solution, self.hint, self.key)
        return verdict.correct, verdict.message


def build():
    items = []

    def topic(key, title, explanation, *questions):
        for i, (q, answer, tip) in enumerate(questions):
            items.append(Task(f"{key}-{i}", unit, title, explanation, q, str(answer), tip))

    unit = "01 · Компьютер"
    topic("io", "Ввод и вывод",
          "Устройства ввода передают данные компьютеру. Устройства вывода передают результат человеку. "
          "Экранный диктор озвучивает текст, а брайлевский дисплей передаёт его на ощупь.",
          ("Микрофон служит для ввода или вывода? Ответьте «ввод» или «вывод».", "ввод|ввода", "Речь попадает в компьютер."),
          ("Наушники. Ввод или вывод?", "вывод|вывода", "В каком направлении идёт звук?"),
          ("Что передаёт текст на ощупь, дисплей Брайля или микрофон?", "дисплей Брайля|брайлевский дисплей|дисплей", "Под пальцами меняются точки."))
    topic("memory", "Память и хранение",
          "Процессор выполняет команды. Оперативная память хранит рабочие данные до отключения питания. "
          "Сохранённые на накопителе файлы доступны после перезапуска.",
          ("Что выполняет команды, процессор или накопитель?", "процессор", "Он производит вычисления."),
          ("Останутся ли данные в обычной оперативной памяти после отключения питания? Да или нет?", "нет", "Для работы ей нужна энергия."),
          ("Куда сохранить проект надолго, на диск или в оперативную память?", "диск|на диск|накопитель|на накопитель", "Выберите постоянное хранилище."))
    topic("files", "Файлы и папки",
          "У файла есть имя и часто расширение после последней точки. Папки группируют файлы. "
          "Путь «Курс / Уроки / пример.py» ведёт через две папки к программе.",
          ("Назовите расширение файла задача.1.py без точки.", "py|.py", "Берите только то, что после последней точки."),
          ("Сколько папок в пути Школа / Класс / Май / план.txt?", 3, "Сам файл не считается."),
          ("В какой папке непосредственно лежит файл Курс / Уроки / пример.py?", "уроки", "Посмотрите на имя перед файлом."))
    topic("keys", "Клавиатурный фокус",
          "Фокус определяет, какой элемент получит нажатие. Tab идёт вперёд, Shift+Tab назад. "
          "Пробел переключает флажок. Escape закрывает окно урока.",
          ("Какая клавиша переводит фокус вперёд?", "tab|таб", "Она находится слева от Q."),
          ("Какую клавишу удерживать вместе с Tab для движения назад?", "shift|шифт", "Та же клавиша меняет регистр."),
          ("Чем переключить флажок?", "пробел|space", "Самая длинная клавиша."))
    unit = "02 · Данные"
    topic("bits", "Биты и байты",
          "Бит принимает одно из двух значений, 0 или 1. В байте 8 бит. Чтобы перейти от байтов к битам, умножайте на 8.",
          ("Сколько значений у одного бита?", 2, "Перечислите ноль и единицу."),
          ("Сколько бит в трёх байтах?", 24, "Три раза по восемь."),
          ("Сколько байтов составляют 80 бит?", 10, "Разделите на восемь."))
    topic("binary", "Двоичная запись",
          "Справа налево веса разрядов равны 1, 2, 4, 8. Сложите веса на местах единиц. "
          "Например, один ноль один означает 4 плюс 1, то есть 5.",
          ("Один один в двоичной системе. Запишите десятичное число.", 3, "Два плюс один."),
          ("Один ноль один ноль. Сколько это в десятичной системе?", 10, "Восемь плюс два."),
          ("Запишите число 6 тремя двоичными цифрами подряд.", "110", "Нужны разряды четыре и два."))
    topic("capacity", "Объём информации",
          "Один кибибайт равен 1024 байтам, один килобайт – 1000 байтам. Число вариантов для n бит равно двум в степени n.",
          ("Сколько байтов в двух кибибайтах?", 2048, "Удвойте 1024."),
          ("Сколько вариантов у трёх бит?", 8, "Дважды два и ещё раз два."),
          ("Сколько бит минимум нужно для выбора одного из 16 равновероятных вариантов?", 4, "Последовательно удваивайте количество вариантов."))
    topic("media", "Изображение и звук",
          "В несжатом изображении число точек равно ширине, умноженной на высоту. В монофонической записи частота в герцах показывает число отсчётов за секунду.",
          ("Сколько пикселей у изображения 8 на 5?", 40, "Умножьте ширину на высоту."),
          ("Сколько байтов займут 10 пикселей по 3 байта без заголовка?", 30, "Для каждого пикселя нужны три байта."),
          ("Сколько отсчётов за две секунды моно при 8000 герц?", 16000, "Умножьте частоту на время."))
    unit = "03 · Логика и алгоритмы"
    topic("logic", "И, ИЛИ, НЕ",
          "Обозначим истину единицей, ложь нулём. И требует двух истин. ИЛИ достаточно одной. НЕ меняет значение на противоположное.",
          ("Чему равно 1 И 0? Ответьте цифрой.", 0, "Оба ли значения истинны?"),
          ("Чему равно 0 ИЛИ 1?", 1, "Есть ли хотя бы одна единица?"),
          ("Чему равно НЕ от результата 1 И 1?", 0, "Сначала выполните И."))
    topic("order", "Алгоритм",
          "Алгоритм – конечная последовательность точных действий. В ветвлении выбор зависит от условия. Цикл повторяет действия.",
          ("К 2 прибавили 3, затем удвоили результат. Что получилось?", 10, "Сначала сложите."),
          ("Если идёт дождь, взять зонт. Это цикл или ветвление?", "ветвление", "Есть выбор в зависимости от погоды."),
          ("Повторить хлопок 4 раза. Это цикл или ветвление?", "цикл", "Действие повторяется."))
    topic("search", "Поиск",
          "Линейный поиск проверяет элементы по очереди. Двоичный поиск в упорядоченном списке сравнивает со средним и отбрасывает неподходящую половину.",
          ("В списке 7, 9, 3 сколько сравнений до тройки при линейном поиске слева?", 3, "Начните с семёрки."),
          ("Требуется ли сортировка для обычного двоичного поиска? Да или нет?", "да", "Иначе нельзя отбросить половину."),
          ("В ряду 1, 3, 5, 7, 9 ищем 7. После сравнения с 5 куда идти, влево или вправо?", "вправо|право", "Семь больше пяти."))
    topic("table", "Таблицы",
          "Таблица состоит из строк и столбцов. В адресе B3 буква обозначает столбец, число – строку. Среднее равно сумме, делённой на количество.",
          ("Назовите номер строки ячейки C12.", 12, "Нужна числовая часть."),
          ("Сколько ячеек в трёх строках по четыре столбца?", 12, "Умножьте размеры."),
          ("Среднее значений 2, 4 и 9?", 5, "Разделите их сумму на три."))
    unit = "04 · Сети и цифровая грамотность"
    topic("net", "Сетевые службы",
          "Клиент отправляет запрос. Сервер отвечает. Служба DNS сопоставляет доменные имена с сетевыми адресами.",
          ("Кто запрашивает страницу, клиент или сервер?", "клиент", "Браузер начинает диалог."),
          ("Кто отвечает браузеру, клиент или сервер?", "сервер", "На нём хранится страница."),
          ("Какая служба ищет адрес по имени? Введите три латинские буквы.", "dns", "Domain Name System."))
    topic("privacy", "Личные данные",
          "Для разных сервисов нужны разные пароли. Одноразовый код вводят только в своём приложении при собственном входе. Резервная копия помогает вернуть данные.",
          ("Можно ли отправить код входа собеседнику? Да или нет?", "нет", "Код подтверждает вашу личность."),
          ("Стоит ли повторять пароль почты в игре? Да или нет?", "нет", "У каждой учётной записи свой пароль."),
          ("Поможет ли отдельная резервная копия вернуть удалённый файл? Да или нет?", "да", "В ней есть сохранённая версия."))
    topic("access", "Доступность информации",
          "Смысл изображения передают текстовым описанием. Заголовки позволяют переходить между разделами. Для видео со звуком полезны субтитры.",
          ("Достаточно ли обозначить ошибку только цветом? Да или нет?", "нет", "Цвет видят не все."),
          ("Что поможет перейти к разделу, заголовок или цвет?", "заголовок", "Экранный диктор распознаёт структуру документа."),
          ("Что передаёт речь на экране, субтитры или фон?", "субтитры", "Диалог можно прочитать."))

    for py in (False, True):
        language = "Python" if py else "NLang"
        unit = ("06" if py else "05") + " · " + language

        def predict(key, title, rule, tip, variants):
            for i, source in enumerate(variants):
                items.append(Task(f"{language}-{key}-{i}", unit, title, rule,
                                  "Что выведет программа? Введите одно число.", run(source, py),
                                  tip, "predict", source, py))

        def show(name):
            return f"print({name})" if py else f"print {name}"

        def assign(name, n):
            return f"{name} = {n}" if py else f"set {name} to {n}"

        def program(*lines):
            return "\n".join(filter(None, lines))

        predict("value", "Переменные",
                "Переменная хранит значение под именем. " + assign("x", 5) + " записывает пять в икс. "
                + show("x") + " выводит текущее значение. Новая запись заменяет старую.",
                "Читайте сверху вниз. Найдите последнее значение перед выводом.",
                [program(assign("x", a), assign("x", b) if b else "", show("x"))
                 for a, b in [(5, 0), (3, 8), (9, -2)]])
        predict("math", "Изменение значения",
                "Знак += прибавляет число и сохраняет результат. Знак -= вычитает, а *= умножает.",
                "Запишите число после каждой команды. Порядок важен.",
                [program(assign("x", 6), op, show("x")) for op in ("x += 2", "x -= 7", "x *= 3\nx += 1")])
        predict("copy", "Копирование числа",
                "Если записать значение икс в игрек, у каждой переменной останется своё число.",
                "Изменение икс не меняет уже скопированное число.",
                [program(assign("x", a), assign("y", "x"), "x += 3", show(name))
                 for a, name in [(4, "y"), (7, "x"), (10, "y")]])
        predict("div", "Деление и остаток",
                "Две косые черты округляют частное вниз. Процент находит остаток. Например, 7 делится на 3 с частным 2 и остатком 1.",
                "Найдите самое большое кратное делителя, которое не больше исходного числа.",
                [program(assign("x", 14), op, show("x")) for op in ("x //= 4", "x %= 4", "x %= 2")])
        predict("if", "Выбор ветви",
                "Если сравнение верно, выполняется первая ветвь. Иначе выполняется else. "
                + ("В Python отступ определяет тело ветви." if py else "В NLang условие закрывается end if."),
                "Равно пяти – это ещё не больше пяти.",
                [program(assign("x", a), "if x > 5" + (":" if py else ""), "    " + show(1),
                         "else" + (":" if py else ""), "    " + show(0), "" if py else "end if")
                 for a in (8, 2, 5)])
        predict("repeat", "Счётный цикл",
                ("for i in range(n) перебирает числа от нуля до n минус один." if py else
                 "repeat n times повторяет команды до end repeat ровно n раз."),
                "Прибавьте двойку столько раз, сколько указано в цикле.",
                [program(assign("x", 1), f"for i in range({n}):" if py else f"repeat {n} times",
                         "    x += 2", "" if py else "end repeat", show("x")) for n in (2, 0, 5)])
        predict("while", "Цикл с условием",
                "while проверяет условие перед каждым повтором. Если оно ложно с самого начала, тело будет пропущено.",
                "Вычитайте два, пока икс положителен. Затем прочтите последнее значение.",
                [program(assign("x", a), "while x > 0" + (":" if py else ""), "    x -= 2",
                         "" if py else "end while", show("x")) for a in (4, 5, -2)])
        predict("sum", "Накопление суммы",
                "Накопитель s хранит промежуточную сумму. Счётчик i увеличивается только после сложения.",
                "Сложите числа от единицы до количества повторов включительно.",
                [program(assign("s", 0), assign("i", 1),
                         f"for j in range({n}):" if py else f"repeat {n} times",
                         "    s += i", "    i += 1", "" if py else "end repeat", show("s"))
                 for n in (3, 4, 6)])

        for key, title, description, wrong, right, cases, hint in [
            ("double", "Удвоение", "Выведите удвоенное значение x.", "x += 2", "x *= 2",
             ((3, 6), (0, 0), (-4, -8)), "Удвоить означает умножить на два."),
            ("minutes", "Перевод времени", "Дано x минут. Выведите число полных часов.", "x %= 60", "x //= 60",
             ((125, 2), (59, 0), (180, 3)), "В часе 60 минут. Нужно целое частное."),
            ("parity", "Чётность", "Выведите 0 для чётного x и 1 для нечётного.", "x //= 2", "x %= 2",
             ((8, 0), (11, 1), (0, 0)), "Используйте остаток от деления на два."),
            ("abs", "Модуль числа", "Выведите расстояние от x до нуля.",
             "if x > 0", "if x < 0", ((-7, 7), (0, 0), (5, 5)), "Меняйте знак только у отрицательных чисел."),
        ]:
            def body(line):
                if key == "abs":
                    return program(line + (":" if py else ""), "    x *= -1", "" if py else "end if", show("x"))
                return program(line, show("x"))
            items.append(Task(f"{language}-{key}", unit, "Практикум. " + title,
                              "Переменная x уже задана. Исправьте программу в поле ответа. Нумерация начинается с вашей первой строки.",
                              description, body(right), hint, "program", body(wrong), py, cases))
    unit = "07 · Тренажёр печати"
    for group, rule, lines in [
        ("Основной ряд", "Найдите выступы на клавишах F и J. На русской раскладке это А и О.", ("фыва", "олдж", "фыва олдж")),
        ("Латинская раскладка", "Положите указательные пальцы на F и J. После нажатия возвращайте их обратно.", ("asdf", "jkl;", "asdf jkl;")),
        ("Синтаксис", "Переключитесь на английскую раскладку. Учитывайте пробелы и знаки.", ("x = 5", "x += 1", "print(x)")),
    ]:
        for line in lines:
            items.append(Task("type-" + str(sum(t.kind == "type" for t in items)), unit, group, rule,
                              "Наберите в точности следующую строку.", line, "Сравните строку посимвольно клавишами со стрелками.",
                              "type", line))
    return tuple(items)


COURSE = build()
CATALOG = COURSE + tuple(extra_tasks(Task))
BY_KEY = {t.key: t for t in COURSE}
INDEX = {t.key: t for t in CATALOG}


class Progress:
    """One local record per exercise. Only first attempts count towards mastery."""
    def __init__(self, settings):
        self.settings = settings
        self.records = {}
        for task in CATALOG:
            try:
                record = json.loads(settings.value("study/" + task.key, "null"))
                if isinstance(record, list) and len(record) == 5 and all(type(n) is int and n >= 0 for n in record):
                    self.records[task.key] = record
            except (TypeError, ValueError):
                continue

    def state(self, task):
        # attempts, independent successes, review level, next date, first completion
        return self.records.get(task.key, [0, 0, 0, 0, 0])

    def record(self, task, correct, helped=False, today=None):
        day = today or date.today().toordinal()
        tries, hits, level, due, first = self.state(task)
        if correct:
            if not helped and due <= day:
                level = min(level + 1, 5)
            if helped:
                level = 0
            due = day + (1, 1, 3, 7, 14, 30)[level]
            first = first or day
        else:
            level, due = 0, day
        row = [tries + 1, hits + int(correct and not helped), level, due, first]
        self.records[task.key] = row
        self.settings.setValue("study/" + task.key, json.dumps(row))
        if not correct:
            key = "mistakes/" + task.key
            self.settings.setValue(key, self.settings.value(key, 0, type=int)+1)
        events = json.loads(self.settings.value("activity/recent", "[]"))
        label = "с подсказкой" if helped else "самостоятельно"
        events.append([day, task.key, label if correct else "ошибка"])
        self.settings.setValue("activity/recent", json.dumps(events[-100:]))
        self.settings.sync()

    def weakness(self, task):
        related = [self.state(t) for t in CATALOG if t.unit == task.unit and (t.topic == task.topic or t.key.startswith("more-"))]
        return (sum(r[1] for r in related) + 1) / (sum(r[0] for r in related) + 2)

    def recommend(self, today=None):
        day = today or date.today().toordinal()
        due = [t for t in CATALOG if 0 < self.state(t)[3] <= day]
        if due:
            return min(due, key=self.weakness)
        return next((t for t in CATALOG if not self.state(t)[4]), min(CATALOG, key=lambda t: self.state(t)[3]))

    def summary(self):
        day = date.today().toordinal()
        done = sum(bool(r[4]) for r in self.records.values())
        new = sum(r[4] == day for r in self.records.values())
        sections = [f"Пройдено {done} из {len(CATALOG)}   ·   {done * 10} очков",
                    f"Новых решений сегодня – {new}. Цель – 3. Без ограничения времени.",
                    f"К повторению – {sum(0 < r[3] <= day for r in self.records.values())}."]
        for unit in dict.fromkeys(t.unit for t in CATALOG):
            rows = [self.state(t) for t in CATALOG if t.unit == unit]
            completed = sum(bool(r[4]) for r in rows)
            sections.append(f"{unit}. {completed} из {len(rows)}" + (" · Раздел освоен!" if completed == len(rows) else ""))
        practice = self.recommend()
        sections.append(f"Рекомендация – {practice.unit}, {practice.topic}.")
        hits = sum(r[1] for r in self.records.values())
        sections.insert(1, f"Уровень {done//10+1}. Самостоятельных решений – {hits}.")
        sections.insert(2, sections.pop())
        topics = {}
        mistakes = {}
        for t in CATALOG:
            name = t.unit + (" · " + t.topic if not t.key.startswith("more-") else "")
            topics.setdefault(name, []).append(bool(self.state(t)[4]))
            mistakes[name] = mistakes.get(name, 0) + self.settings.value("mistakes/"+t.key, 0, type=int)
        sections += ["Частые ошибки"] + [f"{name} – {n}" for name, n in sorted(
            mistakes.items(), key=lambda row: -row[1])[:5] if n]
        sections += ["Освоение тем"] + [f"{name} – {round(100*sum(values)/len(values))}%"
                                         for name, values in topics.items()]
        sections.append("История последних ста попыток")
        for day, key, label in reversed(json.loads(self.settings.value("activity/recent", "[]"))):
            if key in INDEX:
                t = INDEX[key]
                sections.append(f"{date.fromordinal(day):%d.%m.%Y} · {t.unit}, {t.topic} · {label}")
        activity = json.loads(self.settings.value("activity/class", "[]"))
        if activity:
            sections.extend(["Задания преподавателя", *activity])
        return "\n".join(sections)


def explanation(task):
    if task.kind == "predict":
        lines = []
        for n, env, out, event in trace(task.source, task.python):
            state = ", ".join(f"{k} = {v}" for k, v in env.items())
            lines.append(f"Строка {n}. {event} {state}")
        return "\n".join(lines + ["Вывод " + task.solution])
    if task.kind == "program":
        return task.hint + " " + ". ".join(f"При x = {x} получили {y}" for x, y in task.cases)
    if task.kind == "type":
        return f"Совпали все символы. Длина строки с пробелами – {len(task.solution)}."
    return task.hint + " Ответ – " + task.solution.split("|")[0]
