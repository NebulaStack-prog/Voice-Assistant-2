"""One reviewed command at a time. No free text reaches an operating system shell."""
import re
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox, QInputDialog
from nesty.audio.voice import Listener


class Commands:
    def setup_commands(self):
        self.target_window = None
        self.wake = self.preferences_menu.addAction("Слушать «Нести» до выхода из программы")
        self.wake.setCheckable(True)
        self.wake.toggled.connect(self.wake_changed)
        self.wake_timer = QTimer(self, interval=800)
        self.wake_timer.timeout.connect(self.check_wake)
        self.speech.starting.connect(self.interrupt_commands)
        self.voice_generation = 0
        self.background_workers = set()

    def cancel_background(self, worker):
        # A dialog can disappear while a native model or document is still loading.
        # Let the worker finish under the main window, without blocking the dialog.
        if not worker or not worker.isRunning():
            return
        worker.requestInterruption()
        worker.setParent(self)
        self.background_workers.add(worker)
        worker.finished.connect(self.worker_done)
        if not worker.isRunning():
            self.background_workers.discard(worker)
            worker.deleteLater()

    def worker_done(self):
        worker = self.sender()
        if worker in self.background_workers:
            self.background_workers.remove(worker)
            worker.deleteLater()

    def interrupt_commands(self):
        if self.listener:
            self.cancel_voice()

    def wake_changed(self, on):
        if on:
            if QMessageBox.question(self, "Микрофон",
                    "Слушать слово «Нести» в главном окне и редакторе? Микрофон будет активен до отключения в F2 или выхода.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                self.wake.setChecked(False)
                return
            self.wake_timer.start()
        else:
            self.wake_timer.stop()
            self.cancel_voice()

    def check_wake(self):
        if (self.isActiveWindow() and not self.listener and self.speech.quiet()
                and QApplication.activeModalWidget() is None):
            self.toggle_voice("wake")

    def contextual(self, dialog):
        if self.listener:
            self.cancel_voice()
            return
        if getattr(dialog, "worker", None):
            return
        self.toggle_voice("context", dialog)

    def in_dialog(self, target, action):
        from nesty.academy.study import Study
        from nesty.ui.reading import Panel
        if action in ("where", "map"):
            self.where(target)
        elif isinstance(target, Study) and target.route and target.route.isVisible():
            if action in ("again", "code"):
                target.route.repeat()
                return
            if target.route.phone:
                target.route.open_selected()
                return
            target.open_task(target.route.selection)
            if action != "study":
                self.in_dialog(target, action)
        elif isinstance(target, Study):
            methods = {"next": target.advance, "result": target.read_feedback, "theory": target.theory,
                       "progress": target.report, "hint": target.hint, "code": target.repeat,
                       "again": target.repeat, "review": target.practice}
            methods.get(action, lambda: target.notify("Уточните. Можно сказать «Повтори», «Подсказка» или «Прогресс»."))()
        elif isinstance(target, Panel) and action in ("code", "again"):
            target.read()
        elif action == "again" and hasattr(target, "repeat"):
            target.repeat()
        else:
            self.where(target)

    def dispatch(self, worker, target):
        if worker.mode == "wake":
            if worker.action == "awake":
                self.toggle_voice()
            elif worker.message != "Команда не распознана":
                self.wake.setChecked(False)
                self.pose("error", worker.message)
            return
        if not worker.action:
            self.pose("error", worker.message)
            if target or self.auto.isChecked():
                self.say(worker.message)
            return
        if worker.mode == "dictate":
            self.confirm_line(worker.action)
            return
        for action in worker.action.split(";"):
            if target:
                if target.isActiveWindow():
                    self.in_dialog(target, action)
                continue
            if action == "clarify":
                label, ok = QInputDialog.getItem(self, "Уточните команду", "Что открыть?",
                                                 ["Редактор", "Курс", "Справка"], 0, False)
                if not ok:
                    break
                action = {"Редактор": "editor", "Курс": "study", "Справка": "help"}[label]
            if action in ("run", "new", "reset", "delete", "undo") and worker.heard:
                if not self.confirm_action(action, worker.heard):
                    break
            self.voice_action(action)
            if self.listener:
                break

    def extra_command(self, action):
        method, _, argument = action.partition(":")
        if method in ("goto", "replace"):
            if self.goto(int(argument)-1) and method == "replace":
                self.dictate_replace()
            return True
        if method == "create":
            self.replace_line = False
            self.confirm_line(argument)
            return True
        if method == "find":
            self.find_name(argument)
            return True
        extra = {"help": self.voice_help, "where": lambda: self.where(self),
                 "progress": lambda: self.study("report"), "theory": self.study,
                 "undo": self.editor.undo, "delete": lambda: self.line_action("delete"),
                 "copy": lambda: self.line_action("copy"), "up": lambda: self.line_action("up"),
                 "down": lambda: self.line_action("down"), "nextblock": lambda: self.block_jump(1),
                 "again": lambda: self.say(self.speech.last),
                 "edits": self.edit_history, "review": self.study, "hint": self.study}
        if action in extra:
            extra[action]()
            return True
        return False
