import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import unittest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAccessible
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from nesty.window import Window
from nesty.academy.study import Study
from nesty.academy.curriculum import INDEX


from nesty.academy.route import GROUPS


class MapTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Window(QSettings(tmp.name+"/study.ini", QSettings.Format.IniFormat))
        self.w.silent.setChecked(True)
        self.addCleanup(self.w.close)
        self.d = Study(self.w)
        self.addCleanup(self.d.accept)
        self.d.show_map()
        self.r = self.d.route
        self.d.show()
        self.d.activateWindow()
        self.app.processEvents()

    def key(self, key, modifier=Qt.KeyboardModifier.NoModifier):
        QTest.keyClick(self.app.focusWidget(), key, modifier)
        self.app.processEvents()

    def test_resume_and_keep_draft(self):
        self.assertEqual(self.app.focusWidget(), self.r.resume)
        self.key(Qt.Key.Key_Return)
        self.assertTrue(self.d.entry.hasFocus())
        self.d.entry.setPlainText("черновик")
        self.key(Qt.Key.Key_Escape)
        self.assertTrue(self.r.isVisible())
        self.key(Qt.Key.Key_1, Qt.KeyboardModifier.AltModifier)
        self.assertTrue(self.r.nodes[0].hasFocus())
        self.key(Qt.Key.Key_Down)
        self.key(Qt.Key.Key_2, Qt.KeyboardModifier.AltModifier)
        self.assertTrue(self.r.nodes[0].hasFocus())
        self.key(Qt.Key.Key_Down)
        self.key(Qt.Key.Key_Return)
        self.assertEqual(self.d.task, self.r.group[1])
        self.key(Qt.Key.Key_T, Qt.KeyboardModifier.ControlModifier)
        self.r.show_tasks(0)
        self.r.nodes[0].click()
        self.assertEqual(self.d.entry.toPlainText(), "черновик")

    def test_sequential_navigation(self):
        self.assertEqual(len(self.r.nodes), len(GROUPS))
        self.key(Qt.Key.Key_1, Qt.KeyboardModifier.AltModifier)
        self.key(Qt.Key.Key_Return)
        for i, node in enumerate(self.r.nodes):
            self.assertTrue(node.hasFocus())
            self.assertEqual(self.r.selection, GROUPS[0][i])
            self.key(Qt.Key.Key_Down)
        self.key(Qt.Key.Key_Escape)
        self.assertTrue(self.r.nodes[0].hasFocus())
        self.key(Qt.Key.Key_F11)
        self.assertTrue(self.d.expanded)
        self.key(Qt.Key.Key_F11)
        self.assertFalse(self.d.expanded)

    def test_complete_and_continue(self):
        self.r.nodes[0].click()
        self.r.nodes[0].click()
        self.d.entry.setPlainText("ввод")
        self.key(Qt.Key.Key_Return)
        self.assertTrue(self.d.passed)
        self.key(Qt.Key.Key_Escape)
        self.assertIn("Выполнено", self.r.nodes[0].accessibleName())
        self.key(Qt.Key.Key_Return)
        self.assertEqual(self.d.task.key, "io-1")

    def test_all_stops(self):
        seen = set()
        for row in range(len(GROUPS)):
            self.r.show_tasks(row)
            self.app.processEvents()
            for node, task in zip(self.r.nodes, self.r.group, strict=True):
                interface = QAccessible.queryAccessibleInterface(node)
                self.assertEqual(interface.role(), QAccessible.Role.Button)
                self.assertTrue(interface.text(QAccessible.Text.Name))
                seen.add(task.key)
        self.assertEqual(seen, set(INDEX))

    def test_question_context(self):
        for key, wrong, valid in [
            ("io-0", "клавиатура служит для ввода", "Микрофон служит для ввода"),
            ("io-2", "обычный дисплей", "Дисплей Брайля!"),
            ("binary-2", "110 байт", "один один ноль")]:
            self.assertFalse(INDEX[key].assess(wrong)[0])
            self.assertTrue(INDEX[key].assess(valid)[0])

    def test_large_text_keeps_selected_stop_visible(self):
        from nesty.ui.access import reflow
        self.d.accept()
        self.w.change_display("dark", 300)
        d = Study(self.w)
        self.addCleanup(d.accept)
        d.show_map()
        reflow(d)
        d.show()
        d.activateWindow()
        self.app.processEvents()
        d.route.show_tasks(len(GROUPS)-1)
        self.app.processEvents()
        stop = d.route.nodes[-1]
        stop.setFocus()
        QTest.qWait(40)
        self.assertTrue(stop.hasFocus())
        self.assertFalse(stop.visibleRegion().isEmpty())
