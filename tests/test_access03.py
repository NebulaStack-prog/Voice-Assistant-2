import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QAccessible
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from nesty.window import Window
from nesty.academy.study import Study
from nesty.audio.voices_ui import VoiceSettings
from nesty.ui.access import reflow


class AccessTests(unittest.TestCase):
    def test_control_labels_and_focus(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as d:
            w = Window(QSettings(d+"/prefs.ini", QSettings.Format.IniFormat))
            w.narrate.setChecked(False)
            w.show()
            w.change_display("light", 150)
            self.assertEqual(w.factor, 1.5)
            study = Study(w)
            reflow(study)
            study.show()
            study.activateWindow()
            app.processEvents()
            for item in [*study.actions, study.tasks, study.units, study.entry, study.feedback, study.prompt]:
                self.assertTrue(QAccessible.queryAccessibleInterface(item).text(QAccessible.Text.Name))
            QTest.mouseClick(study.entry.viewport(), Qt.MouseButton.LeftButton)
            self.assertFalse(study.entry.property("keyboardFocus"))
            QTest.keyClick(study.entry, Qt.Key.Key_Tab)
            self.assertTrue(app.focusWidget().property("keyboardFocus"))
            study.reject()
            settings = VoiceSettings(w)
            settings.adjust("volume", 72)
            self.assertEqual(w.preferences.value("tts/volume", type=int), 72)
            settings.reject()
            w.close()

    def test_light_toolbar_uses_dark_icons(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as d:
            w = Window(QSettings(d+"/prefs.ini", QSettings.Format.IniFormat))
            w.change_display("light", 150)
            for button in (w.mic, w.options, w.open_editor, w.course_button):
                img = button.icon().pixmap(32, 32).toImage()
                ink = [img.pixelColor(i, j) for i in range(img.width()) for j in range(img.height())
                       if img.pixelColor(i, j).alpha() > 200]
                self.assertTrue(ink)
                self.assertEqual(ink[0].lightness() > 128, button is w.course_button)
            w.close()

    def test_scroll_reveals_entire_field(self):
        from PySide6.QtWidgets import QPlainTextEdit, QScrollArea, QWidget
        from nesty.ui.access import reveal_control
        app = QApplication.instance() or QApplication([])
        area = QScrollArea()
        area.resize(310, 210)
        page = QWidget()
        page.resize(260, 850)
        answer = QPlainTextEdit(page)
        answer.setGeometry(6, 460, 240, 135)
        area.setWidget(page)
        area.show()
        area.activateWindow()
        answer.setFocus()
        app.processEvents()
        area.verticalScrollBar().setValue(310)
        reveal_control(answer)
        bottom = answer.mapTo(area.viewport(), answer.rect().bottomRight()).y()
        self.assertLess(bottom, area.viewport().height())
        self.assertGreaterEqual(bottom, answer.height()-1)
        area.close()
