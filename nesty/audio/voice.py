"""One local, bounded Russian command per explicit request."""
import json
import re
import os
from functools import lru_cache
from pathlib import Path
from queue import Empty, Full, Queue
from time import monotonic
from threading import Lock

from nesty.audio.dictation import LINES, VALUES, dictation_examples, parse_line, tokens
from nesty.core.diagnostics import event
from nesty.audio.intents import clean, CODE_EXAMPLES, code_intent, intent, voice_examples
from PySide6.QtCore import QThread, Signal

MODEL_DIR = Path(__file__).resolve().parents[2] / "vosk-model-small-ru-0.22"
COMMANDS = {
    "открой курс": "study",
    "тренажёр печати": "practice",
    "тренажер печати": "practice",
    "где я нахожусь": "where",
    "где я": "where",
    "хочу программировать": "editor",
    "напишем программу": "editor",
    "давай напишем программу": "editor",
    "открой среду разработки": "editor",
    "перейди в редактор": "editor",
    "повтори": "again",
    "прочитай теорию": "theory",
    "подсказка": "hint",
    "открой справку": "help",
    "следующее задание": "next",
    "мои достижения": "progress",
    "статистика": "progress",
    "прогресс": "progress",
    "повторение": "review",
    "отмени действие": "undo",
    "удали строку": "delete",
    "скопируй строку": "copy",
    "перемести строку вверх": "up",
    "перемести строку вниз": "down",
    "переместить строку вверх": "up",
    "переместить строку вниз": "down",
    "перенеси строку вверх": "up",
    "перенеси строку вниз": "down",
    "следующий блок": "nextblock",
    "история правок": "edits",
    "открой": "clarify",
    "структура программы": "map",
    "шаг назад": "backward",
    "история переменных": "history",
    "следующий шаг": "step",
    "останови отладку": "reset",
    "новая программа": "new",
    "открой редактор": "editor",
    "на главную": "home",
    "запусти программу": "run",
    "прочитай программу": "code",
    "прочитай строку": "line",
    "следующая строка": "next",
    "предыдущая строка": "previous",
    "прочитай результат": "result",
    "перейди к ошибке": "error",
}


def model_path(root):
    # Avoid passing Cyrillic Windows user names through Vosk's narrow path API.
    for folder in (root, root / root.name):
        if all((folder / item).is_file() for item in ("am/final.mdl", "conf/model.conf")):
            break
    else:
        raise FileNotFoundError(f"Проверьте распаковку модели: {root / 'am/final.mdl'} и conf/model.conf")
    if not str(folder).isascii():
        try:
            relative = os.path.relpath(folder, Path.cwd())
        except ValueError:  # Working directory on another drive
            pass
        else:
            if relative.isascii():
                return relative
    return str(folder)


_model_lock = Lock()


def model():
    with _model_lock:
        return _load_model()


@lru_cache(maxsize=1)
def _load_model():
    import vosk
    vosk.SetLogLevel(-1)
    return vosk.Model(model_path(MODEL_DIR))


def decoder(rate, mode="command"):
    from vosk import KaldiRecognizer
    if mode in ("captions", "wake"):
        # A two-word grammar forces unrelated audio into the nearest candidate.
        # Require the full decoder to hear the wake word in isolation.
        recognizer = KaldiRecognizer(model(), rate)
        if mode == "wake":
            recognizer.SetWords(True)
        return recognizer
    phrases = dictation_examples() if mode == "dictate" else [*voice_examples(), *COMMANDS]
    if mode == "dictate":
        phrases.extend(s.replace("VAR", "икс").replace("NUM", "пять")
                       for group in CODE_EXAMPLES.values() for s in group.split("|"))
    else:
        phrases.extend(["создай переменную икс со значением пять", "нести", "потом", "затем", "и затем", "как бы", "ну", "в общем",
                        "перейди к строке", "измени строку", "замени строку", "найди переменную", *VALUES])
    engine = model()
    known = {w for p in phrases for w in p.split() if engine.vosk_model_find_word(w) >= 0}
    phrases = [p for p in phrases if all(w in known for w in p.split())]
    grammar = json.dumps([*phrases, "[unk]"], ensure_ascii=False)
    recognizer = KaldiRecognizer(engine, rate, grammar)
    recognizer.SetWords(True)
    return recognizer


def command(result, mode="command"):
    data = json.loads(result)
    words = data.get("result", [])
    # Dictation and state-changing commands are always reviewed before use.
    scores = [word.get("conf", 0) for word in words]
    if not scores or min(scores) < 0.4 or sum(scores) / len(scores) < 0.72:
        return None
    text = data.get("text", "")
    if not text or "[unk]" in text:
        return None
    if mode == "dictate":
        for word in words:
            value = VALUES.get(word.get("word", ""), "")
            if value.isdecimal() and word.get("conf", 0) < 0.65:
                return None
        return LINES.get(text) or parse_line(text) or code_intent(tokens(text))
    if mode == "wake":
        return "awake" if text == "нести" and len(scores) == 1 and scores[0] >= .9 else None
    if re.search(r"\b(не|нет|отмена|нельзя|никогда|без)\b", text):
        return None
    if " или " in text or ("редактор" in text and "курс" in text and "затем" not in text):
        return "clarify"
    segments = re.split(r"\s+(?:и )?(?:затем|потом)\s+|\s+и\s+", text)
    if len(segments) > 4:
        return None
    actions = []
    for segment in segments:
        phrase = clean(re.sub(r"\b(?:как бы|в общем|нести|значит|э)\b", " ", segment))
        action = COMMANDS.get(phrase)
        if phrase.startswith("создай переменную "):
            proposal = parse_line(phrase)
            if not proposal or not proposal.startswith("set "):
                return None
            action = "create:" + proposal
        line = re.fullmatch(r"(измени строку|замени строку|перейди к строке) (.+)", phrase)
        if line:
            parts = tokens(line[2])
            if len(parts) != 1 or not parts[0].isdecimal():
                return None
            action = ("goto:" if line[1].startswith("перейди") else "replace:") + parts[0]
        if phrase.startswith("найди переменную "):
            name = VALUES.get(phrase.split()[-1])
            if name in ("x", "y", "s", "z"):
                action = "find:" + name
        action = action or intent(phrase)
        if not action:
            return None
        actions.append(action)
    return ";".join(actions)


class Listener(QThread):
    listening = Signal()
    caption = Signal(str, bool)
    mode = "command"
    single_caption = False
    action = None
    heard = ""
    message = "Команда не распознана"

    def interpret(self, result):
        self.action = command(result, self.mode)
        if self.mode == "wake":
            return
        self.heard = json.loads(result).get("text", "")
        if not self.action and self.heard and "[unk]" not in self.heard:
            self.message = "Повторите · " + self.heard[:23]

    def run(self):
        from time import sleep
        sleep(.22)
        if self.isInterruptionRequested():
            return
        try:
            model()
        except FileNotFoundError:
            self.message = "Проверьте папку модели · F1"
            return
        except Exception:
            event("voice-model")
            self.message = "Модель недоступна · F1"
            return
        if self.isInterruptionRequested():
            return
        try:
            import sounddevice as sd
            rate = int(sd.query_devices(kind="input")["default_samplerate"])
            recognizer = decoder(rate, self.mode)
            audio = Queue(maxsize=30)

            def capture(data, frames, timing, status):
                try:
                    audio.put_nowait(bytes(data))
                except Full:
                    pass

            if self.isInterruptionRequested():
                return
            with sd.RawInputStream(samplerate=rate, blocksize=rate // 10,
                                   channels=1, dtype="int16", callback=capture):
                self.listening.emit()
                deadline = monotonic() + 6
                live = self.mode == "captions"
                if self.mode == "wake":
                    deadline = float("inf")
                while (live and not self.single_caption) or monotonic() < deadline:
                    if self.isInterruptionRequested():
                        break
                    try:
                        chunk = audio.get(timeout=0.1)
                    except Empty:
                        continue
                    if recognizer.AcceptWaveform(chunk):
                        if live:
                            text = json.loads(recognizer.Result())["text"]
                            self.caption.emit(text, True)
                            if self.single_caption and text:
                                break
                        else:
                            self.interpret(recognizer.Result())
                            if self.mode == "wake" and not self.action:
                                self.message = "Команда не распознана"
                                continue
                            return
                    elif live:
                        self.caption.emit(json.loads(recognizer.PartialResult())["partial"], False)
            if live:
                self.caption.emit(json.loads(recognizer.FinalResult())["text"], True)
                self.message = "Микрофон выключен"
            else:
                self.interpret(recognizer.FinalResult())
        except Exception:
            self.action = None
            event("input-device")
            self.message = "Проверьте микрофон · F1"
