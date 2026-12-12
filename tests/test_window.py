import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from main import MOODS, Window, side_for


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.preferences = QSettings(
            os.path.join(folder.name, "test.ini"), QSettings.Format.IniFormat
        )
        self.w = Window(self.preferences)
        self.addCleanup(self.w.close)
        self.w.show()
        self.w.activateWindow()
        self.app.processEvents()

    def test_sizes_and_portrait(self):
        for width, height in [(1920, 1080), (1366, 728), (1080, 1920), (800, 600)]:
            side = side_for(QRect(0, 0, width, height))
            self.assertLessEqual(side, min(width, height))
            self.assertAlmostEqual(side**2 / (width * height), 0.25, delta=0.09)
        for side in (400, 540, 720):
            self.w.setFixedSize(side, side)
            self.app.processEvents()
            self.assertGreater(self.w.robot.height(), side / 2)
            self.assertEqual(self.w.grab().toImage().pixelColor(0, 0).alpha(), 0)

    def test_expressions_and_motion(self):
        self.w.motion.setChecked(False)
        self.assertFalse(self.w.robot.timer.isActive())
        self.assertFalse(self.preferences.value("motion", type=bool))
        frames = set()
        for state in MOODS:
            self.w.pose(state)
            frame = self.w.robot.grab().toImage()
            frames.add(bytes(frame.constBits()))
        self.assertEqual(len(frames), 7)
        self.w.idle.timeout.emit()
        self.assertEqual(self.w.robot.state, "sleep")
        self.w.escape()
        self.assertEqual(self.w.robot.state, "ready")

    def test_editor(self):
        w = self.w
        w.setFixedSize(400, 400)
        QTest.keyClick(w, Qt.Key.Key_R, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(w.output.toPlainText(), "55")
        self.assertEqual(w.robot.state, "happy")
        w.learn.setChecked(True)
        w.editor.setPlainText("print 2\nprint x")
        w.execute()
        self.app.processEvents()
        self.assertEqual(w.robot.state, "error")
        self.assertLessEqual(w.minimumSizeHint().width(), 400)
        self.assertTrue(w.jump.isVisible())
        w.jump.click()
        self.assertEqual(w.editor.textCursor().selectedText(), "print x")
        w.feedback[1].click()
        self.assertEqual(sum(w.agent.n), 1)
        w.editor.setPlainText("print 8")
        self.assertTrue(w.jump.isHidden())
        w.escape()
        w.open_editor.click()
        self.assertEqual(w.editor.toPlainText(), "print 8")
