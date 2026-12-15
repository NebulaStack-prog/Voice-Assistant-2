import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QAccessible
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from main import Window
from study import Study
from voices_ui import VoiceSettings
from access import reflow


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
