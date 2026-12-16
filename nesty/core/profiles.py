"""Local student namespaces. Keep 0.2 keys untouched for the original student."""
import json
from PySide6.QtWidgets import QInputDialog


class Profiles:
    sections = ("course/", "study/", "academy/", "exam/", "mistakes/", "activity/", "answers/",
                "assisted/", "draft/", "reader/", "workspace/")

    def __init__(self, base):
        self.base = base
        self.names = json.loads(base.value("students/names", '["Основной"]'))
        self.index = min(max(0, base.value("students/active", 0, type=int)), len(self.names) - 1)

    def key(self, key):
        if self.index and (key + "/").startswith(self.sections):
            return f"students/user{self.index}/" + key
        return key

    def value(self, key, *args, **kwargs):
        return self.base.value(self.key(key), *args, **kwargs)

    def setValue(self, key, value):
        self.base.setValue(self.key(key), value)

    def remove(self, key):
        self.base.remove(self.key(key))

    def contains(self, key):
        return self.base.contains(self.key(key))

    def sync(self):
        self.base.sync()

    def select(self, name):
        if name not in self.names:
            self.names.append(name)
            self.base.setValue("students/names", json.dumps(self.names))
        self.index = self.names.index(name)
        self.base.setValue("students/active", self.index)
        self.sync()

    def choose(self, window):
        name, ok = QInputDialog.getItem(window, "Локальные профили",
                                        "Выберите ученика или введите новое имя",
                                        self.names, self.index, True)
        if ok and name.strip() and name.strip() != self.names[self.index]:
            if not window.confirm_all():
                return
            window.wake.setChecked(False)
            window.cancel_voice()
            window.teacher.setChecked(False)
            window.speech.stop()
            window.speech.last = ""
            window.forget_pages()
            self.select(name.strip()[:48])
            window.switch(False)
            window.pose("ready", "Профиль выбран")
            window.welcome()
