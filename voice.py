"""One local, bounded Russian command per explicit request."""
import json
from functools import lru_cache
from pathlib import Path
from queue import Empty, Full, Queue
from time import monotonic

from PySide6.QtCore import QThread, Signal

MODEL_DIR = Path(__file__).resolve().parent / "vosk-model-small-ru-0.22"
COMMANDS = {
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


@lru_cache(maxsize=1)
def model():
    import vosk
    vosk.SetLogLevel(-1)
    return vosk.Model(str(MODEL_DIR))


def decoder(rate):
    from vosk import KaldiRecognizer
    grammar = json.dumps([*COMMANDS, "[unk]"], ensure_ascii=False)
    recognizer = KaldiRecognizer(model(), rate, grammar)
    recognizer.SetWords(True)
    return recognizer


def command(result):
    data = json.loads(result)
    words = data.get("result", [])
    if not words or any(word.get("conf", 0) < 0.65 for word in words):
        return None
    return COMMANDS.get(data.get("text"))


class Listener(QThread):
    listening = Signal()
    action = None
    message = "Команда не распознана"

    def run(self):
        try:
            model()
        except Exception:
            self.message = "Модель недоступна · F1"
            return
        if self.isInterruptionRequested():
            return
        try:
            import sounddevice as sd
            rate = int(sd.query_devices(kind="input")["default_samplerate"])
            recognizer = decoder(rate)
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
                while monotonic() < deadline:
                    if self.isInterruptionRequested():
                        return
                    try:
                        chunk = audio.get(timeout=0.1)
                    except Empty:
                        continue
                    if recognizer.AcceptWaveform(chunk):
                        self.action = command(recognizer.Result())
                        return
            self.action = command(recognizer.FinalResult())
        except Exception:
            self.action = None
            self.message = "Проверьте микрофон · F1"
