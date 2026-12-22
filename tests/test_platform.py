import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtTest import QTest

from nesty.academy.curriculum import COURSE, BY_KEY, Progress
from nesty.editor.engine import run
from nesty.window import Window
from nesty.audio.speech import speak_input
from nesty.editor.studio import describe, translate, Replay, python_phrase
from nesty.academy.study import Study
from nesty.audio.voice import Listener


class MaterialTests(unittest.TestCase):
    def test_curriculum(self):
        self.assertEqual(len(COURSE), len(BY_KEY))
        self.assertGreaterEqual(len(COURSE), 110)
        self.assertEqual(len({t.unit for t in COURSE}), 7)
        for t in COURSE:
            with self.subTest(key=t.key):
                self.assertTrue(t.assess(t.solution.split("|")[0])[0])
                self.assertFalse(t.assess("")[0])
                self.assertFalse(t.assess("ошибка")[0])
                if t.kind == "program":
                    self.assertFalse(t.assess(t.source)[0])
                    self.assertFalse(t.assess("import os")[0])
                    self.assertFalse(t.assess("print 0")[0])
                if t.source and "NLang" in t.unit:
                    src = ("x = 5\n" if t.kind == "program" else "") + t.source
                    self.assertEqual(run(src), run(translate(src), True))

    def test_history(self):
        replay = Replay("x = 0\nrepeat 300 times\nx += 1\nprint x\nend repeat", False)
        for _ in range(901):
            replay.move(1)
        with self.assertRaises(StopIteration):
            replay.move(1)
        self.assertEqual(len(replay.frames), 400)
        self.assertEqual(replay.move(-1)[2][-1], "299")
        self.assertIn("было 299, стало 300", replay.history())
        self.assertEqual(replay.move(1)[2][-1], "300")

    def test_nested_blocks(self):
        src = 'set x to 3\nrepeat 2 times\nif x >= 2\nprint "OK"\nelse\nprint 1\nend if\nx -= 1\nend repeat'
        self.assertEqual(run(translate(src), True), "OK\nOK")
        for py, code in [(True, translate(src)), (False, src)]:
            current = describe(code, py, 4)
            self.assertIn("со строки 2", current)
            self.assertIn("со строки 3", current)
            self.assertIn("Вложенность 1", current)
        with self.assertRaisesRegex(ValueError, "Строка 2"):
            run("x = 3\nwhile x > 2\nprint x")
        with self.assertRaises(ValueError):
            translate("set range to 5")
        self.assertEqual(python_phrase("print x", "if x == 3:"), "    print(x)")
        self.assertEqual(python_phrase("x /= 2", "    print(x)"), "    x = x // 2")
        self.assertEqual(python_phrase("end if", "    print(x)"), "")

    def test_speech_chunks(self):
        lines = speak_input("Вопрос\n" + "Привет " * 900).decode().splitlines()
        self.assertEqual(lines[0], "Вопрос")
        self.assertLessEqual(max(map(len, lines)), 320)
        self.assertEqual(" ".join(lines).count("Привет"), 900)


class PlatformTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = QSettings(os.path.join(tmp.name, "study.ini"), QSettings.Format.IniFormat)
        self.w = Window(self.store)
        self.addCleanup(self.w.close)
        self.addCleanup(self.w.editor.document().setModified, False)
        self.w.narrate.setChecked(False)
        self.w.show()
        self.w.activateWindow()
        self.app.processEvents()

    def dialog(self, mode="continue"):
        dlg = Study(self.w, mode)
        self.addCleanup(dlg.reject)
        dlg.show()
        dlg.activateWindow()
        self.app.processEvents()
        return dlg

    def test_practice(self):
        p = Progress(self.store)
        p.record(COURSE[1], False, today=10)
        self.assertEqual(p.recommend(10), COURSE[1])
        p.record(COURSE[1], True, today=10)
        self.assertEqual(p.recommend(10), COURSE[0])
        self.assertEqual(Progress(self.store).recommend(11), COURSE[1])
        p.record(COURSE[1], True, today=11)
        self.assertEqual(p.state(COURSE[1])[3], 14)
        p.record(COURSE[1], True, helped=True, today=14)
        self.assertEqual(p.state(COURSE[1])[3], 15)

    def test_course_shortcut(self):
        seen = []
        def check():
            modal = self.app.activeModalWidget()
            seen.append(type(modal))
            if modal:
                modal.reject()
        QTimer.singleShot(60, check)
        QTest.keyClick(self.w, Qt.Key.Key_T, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(seen, [Study])

    def test_course_keyboard(self):
        d = self.dialog()
        self.assertEqual(self.app.focusWidget(), d.entry)
        d.entry.setPlainText("вывод")
        QTest.keyClick(d.entry, Qt.Key.Key_Return)
        self.assertFalse(d.passed)
        self.assertEqual(self.app.focusWidget(), d.feedback)
        QTest.keyClick(d.feedback, Qt.Key.Key_F3)
        self.assertIn("Речь", d.feedback.toPlainText())
        QTest.keyClick(d.feedback, Qt.Key.Key_4, Qt.KeyboardModifier.AltModifier)
        self.assertEqual(self.app.focusWidget(), d.entry)
        d.entry.setPlainText("Ввод")
        QTest.keyClick(d.entry, Qt.Key.Key_Return)
        self.assertTrue(d.passed)
        self.assertIn("10 очков", d.feedback.toPlainText())
        QTest.keyClick(d.feedback, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(d.task, COURSE[1])
        d.jump(COURSE[15])
        d.reject()
        d2 = self.dialog()
        self.assertEqual(d2.task, COURSE[15])
        self.assertIn("10 очков", d2.progress.summary())

    def test_review_and_exam(self):
        d = self.dialog()
        d.entry.setPlainText("черновик")
        d.exam_mode()
        for task in d.exam:
            self.assertEqual(d.task, task)
            d.entry.setPlainText(task.solution.split("|")[0])
            d.check()
        self.assertTrue(d.exam_finished)
        self.assertIn("7 из 7", d.feedback.toPlainText())
        d.exam_mode()
        self.assertEqual(d.entry.toPlainText(), "черновик")
        self.assertFalse(d.progress.records)

    def test_studio_handoff(self):
        d = self.dialog()
        task = BY_KEY["Python-double"]
        d.jump(task)
        d.entry.setPlainText(task.solution)
        d.check()
        self.assertTrue(d.passed)
        previous = self.w.editor.toPlainText()
        d.studio()
        self.assertFalse(d.actions[5].isEnabled())
        self.assertEqual(self.w.editor.toPlainText(), previous)
        task = BY_KEY["NLang-double"]
        d.jump(task)
        d.entry.setPlainText(task.solution)
        d.studio()
        self.assertEqual(self.w.editor.accessibleName(), "Редактор NLang")
        self.assertTrue(self.w.editor.document().isModified())
        self.w.execute()
        self.assertEqual(self.w.output.toPlainText(), "6")

    @patch.object(Listener, "start")
    def test_microphone_does_not_execute(self, start):
        d = self.dialog()
        d.listen()
        d.worker.caption.emit("запусти программу", True)
        d.worker.finished.emit()
        self.assertEqual(d.entry.toPlainText(), "запусти программу")
        self.assertFalse(self.w.output.toPlainText())
        self.assertFalse(d.progress.records)
        d.listen()
        d.cancel()
        d.worker.caption.emit("ввод", True)
        d.worker.finished.emit()
        self.assertEqual(d.entry.toPlainText(), "запусти программу")

    def test_zoom_mute_and_small_window(self):
        d = self.dialog("type")
        self.assertEqual(d.task.kind, "type")
        d.resize(525, 520)
        self.app.processEvents()
        self.assertLessEqual(d.width(), 540)
        for _ in range(20):
            d.scale(1)
        self.assertEqual(self.w.text_size(), 60)
        d.mute()
        with patch.object(self.w.speech, "say") as say:
            d.repeat()
            say.assert_not_called()
        d.scale(0)
        self.assertEqual(self.w.text_size(), 15)

    def test_step_back_and_history(self):
        self.w.load_program(None, "x = 1\nprint x\nx += 2\nprint x")
        for _ in range(4):
            self.w.step()
        self.w.backward()
        self.assertNotIn("Вывод: 1\n3", self.w.output.toPlainText())
        self.w.timeline()
        self.assertIn("было 1, стало 3", self.w.output.toPlainText())
        self.w.step()
        self.assertIn("Вывод: 1\n3", self.w.output.toPlainText())
        self.w.editor.insertPlainText("x")
        self.assertIsNone(self.w.debugger)

    def test_legacy_tabs_are_restored_as_text(self):
        self.w.recovery.setChecked(True)
        self.w.preferences.setValue("draft/source", "print(9)")
        self.w.preferences.setValue("draft/copies", '[[true,"print(9)"],[false,"print 7"]]')
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            self.w.restore_draft()
        self.assertEqual([p.document.toPlainText() for p in self.w.pages], ["print(9)", "print 7"])
        self.assertTrue(all(p.document.isModified() for p in self.w.pages))
        for p in self.w.pages:
            p.document.setModified(False)
        self.assertNotIn("Python", self.w.windowTitle())
        self.assertFalse(any("Python" in a.text() for a in self.w.file_button.menu().actions()))

    def test_draft_recovery(self):
        self.w.recovery.setChecked(True)
        self.w.load_program(None, "print 1")
        self.w.editor.insertPlainText("#")
        self.w.save_draft()
        source = self.w.editor.toPlainText()
        self.w.editor.document().setModified(False)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            self.w.restore_draft()
        self.assertEqual(self.w.editor.accessibleName(), "Редактор NLang")
        self.assertIsNone(self.w.path)
        self.assertEqual(self.w.editor.toPlainText(), source)
        self.assertTrue(self.w.editor.document().isModified())
        self.w.recovery.setChecked(False)
        self.assertFalse(self.store.contains("draft/source"))

    def test_classroom(self):
        from nesty.academy.assignments import make_assignment, parse_assignment
        data = make_assignment("x *= 3\nprint x", False, "Утройте x", ["0", "1", "5"])
        task = parse_assignment(data)
        d = self.dialog(task)
        self.assertTrue(d.custom)
        self.assertNotIn("x *=", d.entry.toPlainText())
        d.check()
        self.assertIn("ожидалось", d.feedback.toPlainText())
        d.entry.setPlainText("print x * 3")
        d.check()
        self.assertIn("Верно", d.feedback.toPlainText())
        self.assertFalse(d.progress.records)

    def test_classroom_files(self):
        from pathlib import Path
        from nesty.academy.assignments import parse_assignment
        for path in (Path(__file__).resolve().parents[1] / "lessons").glob("*.json"):
            self.assertGreaterEqual(len(parse_assignment(path.read_bytes()).cases), 2)
        for data in [b"{}", b"[", b" " * 16001, b'{"language":"Python","question":"q","cases":[[0,1],[0,2]]}']:
            with self.assertRaises(ValueError):
                parse_assignment(data)

    def test_full_keyboard_path(self):
        d = self.dialog()
        d.jump(BY_KEY["NLang-math-0"])
        d.entry.setPlainText("8")
        QTest.keyClick(d.entry, Qt.Key.Key_Return)
        self.assertTrue(d.passed)
        QTest.keyClick(d.feedback, Qt.Key.Key_E, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.w.editor.accessibleName(), "Редактор NLang")
        self.w.activateWindow()
        self.app.processEvents()
        with patch.object(self.w, "say") as say:
            QTest.keyClick(self.w.editor, Qt.Key.Key_L, Qt.KeyboardModifier.ControlModifier)
            self.assertIn("x увеличить на 2", say.call_args.args[0])
        for _ in range(3):
            QTest.keyClick(self.w.editor, Qt.Key.Key_F7)
        self.assertIn("Вывод: 8", self.w.output.toPlainText())
        QTest.keyClick(self.w.editor, Qt.Key.Key_F7, Qt.KeyboardModifier.AltModifier)
        self.assertIn("было 6, стало 8", self.w.output.toPlainText())
        path = self.store.fileName()+".nlang"
        with patch("nesty.window.QFileDialog.getSaveFileName", return_value=(path, "")):
            QTest.keyClick(self.w.editor, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
        with open(path, encoding="utf-8") as file:
            self.assertEqual(run(file.read(), False), "8")

    def test_code_narration(self):
        from nesty.editor.studio import narrate_source
        message = narrate_source("if x != 3:\n    x -= 1\nprint(x)")
        for word in ("двоеточие", "Отступ 4", "Без отступа", "не равно", "уменьшить"):
            self.assertIn(word, message)

    def test_course_from_first_run(self):
        from nesty.academy.academy import Academy
        first = Academy(self.w)
        self.addCleanup(first.reject)
        first.show()
        first.activateWindow()
        self.app.processEvents()
        QTest.keyClick(first.next, Qt.Key.Key_T, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(first.course_requested)
        self.assertFalse(first.isVisible())
