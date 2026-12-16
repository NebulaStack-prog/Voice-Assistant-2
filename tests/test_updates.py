import os
import json
import unittest
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from nesty.editor.engine import run, spoken_code
from nesty.window import Window
from nesty.audio.voice import command


def heard(text, mode="command"):
    return command(json.dumps({"text": text, "result": [{"conf": 1.0}]}), mode)


class SyntaxTests(unittest.TestCase):
    def test_comparisons(self):
        for op in (">", "<", ">=", "<=", "==", "!="):
            for x in (4, 5, 6):
                expected = {">": x > 5, "<": x < 5, ">=": x >= 5,
                            "<=": x <= 5, "==": x == 5, "!=": x != 5}[op]
                src = f"set x to {x}\nif x{op}5\nprint 1\nelse\nprint 0\nend if"
                self.assertEqual(run(src), str(int(expected)))

    def test_math(self):
        for op, answer in [("+", 9), ("-", 5), ("*", 14), ("/", 3), ("//", 3), ("%", 1)]:
            for expr in (f"x{op}2", f"x {op}= 2", f"set x to x {op} 2", f"x=x{op}2"):
                self.assertEqual(run("set x to 7\n" + expr + "\nprint x"), str(answer))
        self.assertEqual(run("x=5\nprint x + 1\nprint x"), "6\n5")
        self.assertEqual(run("set x to 3\nwhile x>0\nprint x\nx-=1\nend while"), "3\n2\n1")

    def test_bad_expressions(self):
        for line in ["x /= 0", "x %= 0", "x = x**2", "x = call()", "x = y + 1"]:
            with self.assertRaisesRegex(ValueError, "Строка 2"):
                run("set x to 1\n" + line)

    def test_read_signs(self):
        self.assertEqual(spoken_code("if x<=10"), "if x меньше или равно 10")
        self.assertIn("уменьшить на", spoken_code("x-=2"))

    def test_rephrasing(self):
        for text, action in [("выполни код", "run"), ("открой мне редактор кода", "editor"),
                             ("зачитай мне результат", "result"), ("перейди на строку выше", "previous"),
                             ("покажи ошибку в программе", "error"), ("запусти пожалуйста мой код", "run")]:
            self.assertEqual(heard(text), action, text)
        for text in ["не запускай программу", "не надо", "добрый день", "новый", "погода в москве", "запусти игру"]:
            self.assertIsNone(heard(text), text)

    def test_dictation(self):
        for text, code in [("пусть икс будет десять", "set x to 10"),
                           ("икс равно двадцать пять", "set x to 25"),
                           ("икс плюс два", "x += 2"), ("раздели икс на два", "x /= 2"),
                           ("пока икс больше нуля", "while x > 0"), ("конец пока", "end while"),
                           ("если икс меньше или равно десяти", "if x <= 10"),
                           ("если икс не равен игрек", "if x != y"),
                           ("конец условия", "end if"), ("иначе", "else")]:
            self.assertEqual(heard(text, "dictate"), code, text)


class Controls(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.w = Window()
        self.addCleanup(self.w.close)
        self.addCleanup(self.w.editor.document().setModified, False)
        self.w.show()
        self.w.activateWindow()
        self.app.processEvents()

    def test_keyboard_ring_after_mouse(self):
        QTest.mouseClick(self.w.open_editor, Qt.MouseButton.LeftButton)
        self.assertFalse(self.w.editor.property("keyboardFocus"))
        QTest.keyClick(self.w.editor, Qt.Key.Key_Tab)
        self.assertTrue(self.app.focusWidget().property("keyboardFocus"))

    def test_reverse_operator(self):
        self.w.new_file()
        def flip():
            box = self.app.activeModalWidget()
            QTest.keyClick(box, Qt.Key.Key_F3)
            box.defaultButton().click()
        with patch.object(self.w, "say"):
            QTimer.singleShot(60, flip)
            self.w.confirm_line("x -= 2")
        self.assertEqual(self.w.editor.toPlainText(), "x += 2")

    def test_command_confirmation_cancel(self):
        QTimer.singleShot(40, lambda: self.app.activeModalWidget().reject())
        self.assertFalse(self.w.confirm_action("run", "выполни код"))


class CodeIntentTests(unittest.TestCase):
    def test_reworded_dictation(self):
        for phrase, target in [("прибавь к икс пять", "x += 5"), ("запиши семь в икс", "set x to 7"),
                               ("выведи на экран зет", "print z"), ("отними от икс три", "x -= 3"),
                               ("скажи чему равен игрек", "print y"), ("не прибавь к икс один", None)]:
            self.assertEqual(heard(phrase, "dictate"), target)

    def test_uncertain_number(self):
        data = {"text": "пока икс больше два", "result": [{"conf": 1.0, "word": "икс"},
                                                         {"conf": 0.6, "word": "два"}]}
        self.assertIsNone(command(json.dumps(data), "dictate"))
