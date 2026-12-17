"""Optional local Russian speech. Piper is a separate, user-installed CLI."""
import os
import re
import json
from time import sleep, monotonic
from pathlib import Path
import subprocess
import sys
import textwrap
import threading
from PySide6.QtCore import QThread, Signal
from PySide6.QtTextToSpeech import QTextToSpeech


VOICES = {"irina": "Ирина", "denis": "Денис"}


def package_files(voice="irina"):
    if voice not in VOICES:
        raise ValueError("Unknown Piper voice")
    if os.name == 'nt':
        root = Path(os.environ["LOCALAPPDATA"]) / "NESTIMS" / "NestyVoice"
        python = root / "Scripts" / "python.exe"
    else:
        root = Path(sys.prefix)
        python = Path(sys.executable)
    return python, root / "voices" / f"ru_RU-{voice}-medium.onnx"


def available(voice="irina"):
    python, model = package_files(voice)
    return python.is_file() and model.is_file() and Path(str(model) + ".json").is_file()


def model_config(path):
    try:
        model = Path(path)
        if not model.is_file() or not package_files()[0].is_file():
            return None
        with open(str(path)+".json", encoding="utf-8") as file:
            rate = int(json.loads(file.read(2000000))["audio"]["sample_rate"])
        if 8000 <= rate <= 96000:
            return rate
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        return None


TERMS = dict(zip("python nlang print if else while repeat end for in range return def true false x y z".split(),
                 "пайтон энлэнг принт иф элс уайл рипит энд фор ин рейндж ритёрн дэф тру фолс икс игрек зет".split()))


def pronounce(text, literal=False):
    if literal:
        from nesty.editor.engine import SPOKEN
        for sign, spoken in sorted(SPOKEN.items(), key=lambda pair: -len(pair[1])):
            names = {"+": "плюс", "-": "минус", "*": "звёздочка", "/": "слеш", "=": "равно",
                     "<": "меньше", ">": "больше", "!": "восклицательный знак", "%": "процент"}
            if spoken != "равно":
                text = text.replace(spoken, " ".join(names[c] for c in sign))
    return re.sub(r"\b[A-Za-z]+\b", lambda m: TERMS.get(m[0].lower(), m[0]), text)


def speak_input(text):
    chunks = (part for line in text.splitlines() for part in textwrap.wrap(line, width=320))
    return ("\n".join(chunks) + "\n").encode("utf-8")


# Run inside the isolated NestyVoice interpreter, never in the GUI process.
# eSpeak's Windows file API can fall back to a build-time D:/a/... path
# when its data directory contains non-ASCII characters.
_PIPER_SETUP = """
import os
import sys
from piper.phonemize_espeak import ESPEAK_DATA_DIR
os.chdir(ESPEAK_DATA_DIR.parent)
data_dir = ESPEAK_DATA_DIR.name
if not os.path.isfile(os.path.join(data_dir, "phontab")):
    sys.exit(42)
"""

_PIPER_STREAM = _PIPER_SETUP + """
from piper import PiperVoice, SynthesisConfig
voice = PiperVoice.load(sys.argv[1], espeak_data_dir=data_dir)
config = SynthesisConfig(length_scale=float(sys.argv[2]), volume=float(sys.argv[3]))
for line in sys.stdin:
    if line.strip():
        for chunk in voice.synthesize(line.strip(), config):
            sys.stdout.buffer.write(chunk.audio_int16_bytes)
            sys.stdout.buffer.flush()
"""


class Narrator(QThread):
    """Stream signed mono PCM, with pipe backpressure even for a long document."""
    def __init__(self, owner, text, slow):
        super().__init__(owner)
        self.text = text
        self.slow = slow
        self.paused = False
        self.model = package_files()[1]
        self.rate = 22050
        self.speed = 1.25 if slow else 1.0
        self.volume = 1.0
        self.process = None
        self.failed = False
        self.failure = "Сбой синтеза Piper"

    def stop(self):
        self.requestInterruption()
        process = self.process
        if process is not None and process.poll() is None:
            try:
                process.kill()
            except OSError:
                pass

    def run(self):
        try:
            self.failure = "Ошибка вывода звука"
            import sounddevice as sd
            with sd.RawOutputStream(samplerate=self.rate, latency="low", channels=1, dtype="int16") as stream:
                self.failure = "Сбой синтеза Piper"
                try:
                    self.stream_to(stream.write)
                except sd.PortAudioError:
                    self.failure = "Ошибка вывода звука"
                    self.failed = True
        except Exception:
            self.failed = True

    def stream_to(self, write):
        python, model = package_files()[0], self.model
        args = [str(python), "-I", "-X", "utf8", "-c", _PIPER_STREAM,
                str(model.absolute()), str(self.speed), str(self.volume)]
        with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, cwd=str(model.parent),
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
            self.process = proc
            def feed():
                try:
                    with proc.stdin:
                        proc.stdin.write(speak_input(self.text))
                except OSError:
                    pass
            sender = threading.Thread(target=feed, daemon=True)
            sender.start()
            empty = True
            try:
                while not self.isInterruptionRequested():
                    if self.paused:
                        sleep(.025)
                        continue
                    chunk = proc.stdout.read(1024)
                    if not chunk:
                        break
                    empty = False
                    if not self.isInterruptionRequested():
                        write(chunk)
                if not self.isInterruptionRequested():
                    code = proc.wait()
                    self.failed = code != 0 or empty
                    if code == 42:
                        self.failure = "Нет таблицы звуков Piper (phontab)"
            finally:
                if proc.poll() is None:
                    proc.kill()
                sender.join()
                self.process = None


class Speech(QTextToSpeech):
    fallback = Signal(str)
    starting = Signal()

    def __init__(self, owner):
        super().__init__(owner)
        self.prefs = owner.preferences
        self.stopped_at = monotonic()
        self.stateChanged.connect(self.mark_state)
        self.active = None
        self.jobs = set()
        self.last = ""
        self.default_voice = None
        self.retried = False
        self.generation = 0

    def mark_state(self, *args):
        self.stopped_at = monotonic()

    def quiet(self):
        return not self.jobs and self.state() in (self.State.Ready, self.State.Error) and monotonic()-self.stopped_at > .5

    def configure(self):
        if self.default_voice is None:
            self.default_voice = self.voice()
        chosen = self.prefs.value("tts/name", "", type=str)
        voice = next((v for v in self.availableVoices() if v.name() == chosen), self.default_voice)
        if voice and voice.name() and voice.name() != self.voice().name():
            self.setVoice(voice)
        self.setPitch(self.prefs.value("tts/pitch", 0, type=int)/100)
        self.setVolume(self.prefs.value("tts/volume", 100, type=int)/100)
        self.setRate(max(-1, self.prefs.value("tts/rate", 0, type=int)/100
                         - (.3 if self.prefs.value("slow", False, type=bool) else 0)))

    def pause_resume(self):
        if self.active:
            self.active.paused = not self.active.paused
        elif super().state() == self.State.Paused:
            super().resume()
        else:
            super().pause()

    def faster(self, delta):
        value = self.prefs.value("tts/rate", 0, type=int)
        self.prefs.setValue("tts/rate", min(100, max(-80, value+delta)))
        playing = self.state() == self.State.Speaking
        self.configure()
        if playing and self.neural():
            self.say(self.last)

    def try_backup(self):
        if self.retried or not self.last or self.prefs.value("silent", False, type=bool):
            return False
        self.retried = True
        backup = next((name for name in VOICES if available(name)), None)
        if backup and not self.neural():
            self.choose("@" + backup)
            self.say(self.last, retry=True)
            return True
        for voice in self.availableVoices():
            if voice.name() != self.voice().name():
                self.setVoice(voice)
                super().say(pronounce(self.last))
                return True
        return False

    def choose(self, key):
        self.stop()
        voice = key[1:] if key.startswith("@") else ""
        self.prefs.setValue("tts/piper", voice)
        if not voice:
            self.prefs.setValue("tts/name", key)
        self.configure()

    def selected_voice(self):
        if self.prefs.contains("tts/piper"):
            voice = self.prefs.value("tts/piper", "", type=str)
        elif self.prefs.value("tts/custom", False, type=bool):
            voice = "custom"
        else:
            voice = "irina" if self.prefs.value("irina", False, type=bool) else ""
        if voice == "custom":
            return voice if model_config(self.prefs.value("tts/model", "", type=str)) else ""
        return voice if voice in VOICES and available(voice) else ""

    def neural(self):
        return bool(self.selected_voice())

    def state(self):
        if self.neural():
            return self.State.Speaking if self.active else self.State.Ready
        return super().state()

    def stop(self, *args):
        if self.active:
            self.active.stop()
            self.active = None
        super().stop()

    def say(self, text, retry=False):
        self.stop()
        self.generation += 1
        self.starting.emit()
        self.last = text
        self.retried = retry
        text = pronounce(text, self.prefs.value("tts/literal", False, type=bool))
        if not text.strip():
            return
        voice = self.selected_voice()
        if not voice:
            super().say(text)
            return
        worker = Narrator(self, text, self.prefs.value("slow", False, type=bool))
        if voice == "custom":
            worker.model = Path(self.prefs.value("tts/model", "", type=str))
        else:
            worker.model = package_files(voice)[1]
        worker.rate = model_config(worker.model) or 22050
        worker.speed = max(.5, worker.speed - self.prefs.value("tts/rate", 0, type=int)/150)
        worker.volume = self.prefs.value("tts/volume", 100, type=int)/100
        self.active = worker
        self.jobs.add(worker)
        worker.finished.connect(self.finished_job)
        worker.start()

    def finished_job(self):
        self.mark_state()
        job = self.sender()
        self.jobs.discard(job)
        job.deleteLater()
        if self.active is job:
            self.active = None
            if job.failed:
                self.retried = True
                self.choose(self.prefs.value("tts/name", "", type=str))
                self.fallback.emit(job.failure)
                super().say(job.text)

    def shutdown(self):
        self.stop()
        for worker in list(self.jobs):
            worker.stop()
            worker.wait()


class Tone(QThread):
    """Short non-blocking cues, always accompanied by text."""
    def play(self, event, changes):
        if self.isRunning() or sys.platform != "win32":
            return
        if event and not changes:
            self.notes = (760,) if "истинно" in event else (380,) if "ложно" in event else (520, 520)
        elif changes:
            _, old, new = changes[0]
            self.notes = (600,) if old is None else (440, 700) if new > old else (700, 440)
        else:
            self.notes = (800,)
        self.start()

    def run(self):
        import winsound
        for note in self.notes:
            try:
                winsound.Beep(note, 65)
            except RuntimeError:
                break
