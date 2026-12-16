import unittest
from tempfile import TemporaryDirectory
from PySide6.QtCore import QSettings
from nesty.academy.curriculum import CATALOG, COURSE, Progress
from nesty.core.profiles import Profiles


class Course03(unittest.TestCase):
    def test_all_questions(self):
        self.assertEqual(len(CATALOG), 175)
        self.assertEqual(len({t.key for t in CATALOG}), 175)
        for t in CATALOG:
            self.assertTrue(t.assess(t.solution.split("|")[0])[0], t.key)

    def test_old_profile_and_history(self):
        with TemporaryDirectory() as temp:
            raw = QSettings(temp+"/ученик.ini", QSettings.Format.IniFormat)
            raw.setValue("study/io-0", "[2,1,1,6,5]")
            settings = Profiles(raw)
            self.assertEqual(Progress(settings).state(COURSE[0])[4], 5)
            settings.select("Гость")
            p = Progress(settings)
            self.assertFalse(p.records)
            p.record(COURSE[0], False)
            self.assertIn("Ввод и вывод", p.summary())
            settings.select("Основной")
            self.assertEqual(Progress(Profiles(raw)).state(COURSE[0])[4], 5)
