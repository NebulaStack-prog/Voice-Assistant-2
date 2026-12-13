"""One local, bounded Russian command per explicit request."""
import json
import os
from functools import lru_cache
from pathlib import Path
from queue import Empty, Full, Queue
from time import monotonic

from dictation import LINES
from PySide6.QtCore import QThread, Signal

MODEL_DIR = Path(__file__).resolve().parent / "vosk-model-small-ru-0.22"
COMMANDS = {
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


@lru_cache(maxsize=1)
def model():
    import vosk
    vosk.SetLogLevel(-1)
    return vosk.Model(model_path(MODEL_DIR))


def decoder(rate, mode="command"):
    from vosk import KaldiRecognizer
    if mode == "captions":
        return KaldiRecognizer(model(), rate)
    phrases = LINES if mode == "dictate" else COMMANDS
    grammar = json.dumps([*phrases, "[unk]"], ensure_ascii=False)
    recognizer = KaldiRecognizer(model(), rate, grammar)
    recognizer.SetWords(True)
    return recognizer


def command(result, mode="command"):
    data = json.loads(result)
    words = data.get("result", [])
    if not words or any(word.get("conf", 0) < 0.65 for word in words):
        return None
    return (LINES if mode == "dictate" else COMMANDS).get(data.get("text"))


class Listener(QThread):
    listening = Signal()
    caption = Signal(str, bool)
    mode = "command"
    single_caption = False
    action = None
    message = "Команда не распознана"

    def run(self):
        try:
            model()
        except FileNotFoundError:
            self.message = "Проверьте папку модели · F1"
            return
        except Exception:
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
                            self.action = command(recognizer.Result(), self.mode)
                            return
                    elif live:
                        self.caption.emit(json.loads(recognizer.PartialResult())["partial"], False)
            if live:
                self.caption.emit(json.loads(recognizer.FinalResult())["text"], True)
                self.message = "Микрофон выключен"
            else:
                self.action = command(recognizer.FinalResult(), self.mode)
        except Exception:
            self.action = None
            self.message = "Проверьте микрофон · F1"
