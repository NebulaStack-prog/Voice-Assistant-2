"""Accessible voice controls shared by reader, studio and course."""
from pathlib import Path
import os
import sys
from PySide6.QtCore import QProcess, Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QComboBox, QSlider, QPushButton,
                               QLabel, QCheckBox, QFileDialog, QMessageBox)
from nesty.audio.speech import available, model_config


class VoiceSettings(QDialog):
    def __init__(self, owner):
        super().__init__(owner)
        self.setWindowTitle("Озвучивание")
        self.resize(490, 450)
        self.window_owner = owner
        self.s = owner.speech
        self.prefs = owner.preferences
        self.setStyleSheet("QDialog {background:#132239;} QComboBox {background:#263951; padding:6px;}")
        self.setStyleSheet(self.styleSheet().replace("#132239", owner.bg).replace("#263951", owner.bg))
        box = QVBoxLayout(self)
        self.combo = QComboBox()
        self.combo.setAccessibleName("Голос")
        box.addWidget(self.combo)
        self.reload()
        self.combo.activated.connect(self.select)
        self.sliders = {}
        for label, key, low, default in [("Скорость", "rate", -80, 0), ("Громкость", "volume", 0, 100),
                                         ("Высота системного голоса", "pitch", -100, 0)]:
            title = QLabel(label)
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setAccessibleName(label)
            slider.setRange(low, 100)
            slider.setValue(self.prefs.value("tts/"+key, default, type=int))
            slider.valueChanged.connect(lambda value, k=key: self.adjust(k, value))
            box.addWidget(title)
            box.addWidget(slider)
            self.sliders[key] = slider
        self.sliders["pitch"].setEnabled(not self.s.neural())
        literal = QCheckBox("Читать операторы по знакам")
        literal.setChecked(self.prefs.value("tts/literal", False, type=bool))
        literal.toggled.connect(lambda value: self.prefs.setValue("tts/literal", value))
        box.addWidget(literal)
        self.samples = QComboBox()
        self.samples.setAccessibleName("Текст для сравнения голосов")
        self.samples.addItem("Знакомство", "Привет! Я Нести. Начнём с примера или продолжим последний урок?")
        self.samples.addItem("Объяснение", "Представьте коробку с надписью икс. Положите в неё пять фишек. Добавьте ещё две. Сколько фишек в коробке теперь?")
        self.samples.addItem("Чтение кода", "Строка три. Если икс меньше или равно десяти. Отступ. Вывести икс плюс один.")
        box.addWidget(self.samples)
        self.status = QLabel("Настройки сохраняются при изменении.")
        self.status.setWordWrap(True)
        box.addWidget(self.status)
        for label, fn in [("Прослушать", self.preview), ("Установить Ирину", self.install),
                          ("Добавить модель Piper", self.add), ("Закрыть", self.accept)]:
            button = QPushButton(label)
            button.clicked.connect(fn)
            box.addWidget(button)
        self.combo.setFocus()

    def reload(self):
        self.combo.clear()
        self.combo.addItem("Системный по умолчанию", "")
        for v in self.s.availableVoices():
            self.combo.addItem(v.name() + " · " + v.locale().name(), v.name())
        if available():
            self.combo.addItem("Ирина · Piper", "@irina")
        custom = self.prefs.value("tts/model", "", type=str)
        if custom:
            self.combo.addItem(Path(custom).stem + " · Piper", "@custom")
        name = self.prefs.value("tts/name", "", type=str)
        if self.s.neural():
            name = "@custom" if self.prefs.value("tts/custom", False, type=bool) else "@irina"
        self.combo.setCurrentIndex(max(0, self.combo.findData(name)))

    def select(self, index):
        self.s.stop()
        key = self.combo.itemData(index) or ""
        self.prefs.setValue("tts/custom", key == "@custom")
        self.window_owner.irina.blockSignals(True)
        self.window_owner.irina.setChecked(key == "@irina")
        self.window_owner.irina.blockSignals(False)
        self.prefs.setValue("irina", key == "@irina")
        if not key.startswith("@"):
            self.prefs.setValue("tts/name", key)
        self.s.configure()
        self.sliders["pitch"].setEnabled(not self.s.neural())

    def adjust(self, key, value):
        self.prefs.setValue("tts/"+key, value)
        self.s.configure()

    def preview(self):
        if self.window_owner.silent.isChecked():
            self.status.setText("Встроенная речь отключена. Включите её через Ctrl+Shift+M.")
            return
        self.s.stop()
        self.window_owner.say(self.samples.currentData())

    def add(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите доверенную модель Piper", "", "Piper (*.onnx)")
        if not path:
            return
        if not model_config(path):
            self.status.setText("Нужны модель ONNX и файл .onnx.json с частотой звука. Сначала установите Ирину.")
            return
        self.prefs.setValue("tts/model", path)
        self.reload()
        self.combo.setCurrentIndex(self.combo.findData("@custom"))
        self.select(self.combo.currentIndex())

    def install(self):
        owner = self.window_owner
        if getattr(owner, "installation", None) is not None:
            self.status.setText("Установка уже идёт.")
            return
        directory = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
        if sys.platform != "win32" or not (directory/"install_voice.cmd").is_file():
            self.status.setText("Установщик голоса доступен в версии Windows.")
            return
        if QMessageBox.question(self, "Ирина", "Загрузить Piper и русскую модель? Требуются интернет и Python 3.12.") != QMessageBox.StandardButton.Yes:
            return
        owner.installation = proc = QProcess(owner)
        proc.setWorkingDirectory(str(directory))
        proc.setStandardOutputFile(QProcess.nullDevice())
        proc.setStandardErrorFile(QProcess.nullDevice())
        proc.finished.connect(owner.voice_installed)
        proc.errorOccurred.connect(owner.voice_install_error)
        self.status.setText("Установка продолжается в фоне. Не закрывайте Nesty.")
        proc.start(os.environ.get("COMSPEC", "cmd.exe"), ["/d", "/c", "install_voice.cmd", "quiet"])
