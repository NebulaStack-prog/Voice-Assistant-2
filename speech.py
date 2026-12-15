"""Optional local Russian speech. Piper is a separate, user-installed CLI."""
import os
from pathlib import Path
import subprocess
import sys
import textwrap
import threading
from PySide6.QtCore import QThread, Signal
from PySide6.QtTextToSpeech import QTextToSpeech


def package_files():
    if os.name == 'nt':
        root = Path(os.environ["LOCALAPPDATA"]) / "NESTIMS" / "NestyVoice"
        python = root / "Scripts" / "python.exe"
    else:
        root = Path(sys.prefix)
        python = Path(sys.executable)
    return python, root / "voices" / "ru_RU-irina-medium.onnx"


def available():
    python, model = package_files()
    return python.is_file() and model.is_file() and Path(str(model) + ".json").is_file()


def speak_input(text):
    chunks = (part for line in text.splitlines() for part in textwrap.wrap(line, width=320))
    return ("\n".join(chunks) + "\n").encode("utf-8")


class Narrator(QThread):
    """Stream signed mono PCM, with pipe backpressure even for a long document."""
    def __init__(self, owner, text, slow):
        super().__init__(owner)
        self.text = text
        self.slow = slow
        self.process = None
        self.failed = False

    def stop(self):
        self.requestInterruption()
        if self.process is not None and self.process.poll() is None:
            try:
                self.process.kill()
            except OSError:
                pass

    def run(self):
        try:
            import sounddevice as sd
            with sd.RawOutputStream(samplerate=22050, channels=1, dtype="int16") as stream:
                self.stream_to(stream.write)
        except Exception:
            self.failed = True

    def stream_to(self, write):
        python, model = package_files()
        args = [str(python), "-I", "-X", "utf8", "-m", "piper", "-m", str(model),
                "--output-raw", "--length-scale", "1.25" if self.slow else "1.0"]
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
                    chunk = proc.stdout.read(4096)
                    if not chunk:
                        break
                    empty = False
                    write(chunk)
                if not self.isInterruptionRequested():
                    self.failed = proc.wait() != 0 or empty
            finally:
                if proc.poll() is None:
                    proc.kill()
                sender.join()
                self.process = None


class Speech(QTextToSpeech):
    fallback = Signal()

    def __init__(self, owner):
        super().__init__(owner)
        self.prefs = owner.preferences
        self.active = None
        self.jobs = set()

    def neural(self):
        return self.prefs.value("irina", False, type=bool) and available()

    def state(self):
        if self.neural():
            return self.State.Speaking if self.active else self.State.Ready
        return super().state()

    def stop(self, *args):
        if self.active:
            self.active.stop()
            self.active = None
        super().stop()

    def say(self, text):
        self.stop()
        if not text.strip():
            return
        if not self.neural():
            super().say(text)
            return
        worker = Narrator(self, text, self.prefs.value("slow", False, type=bool))
        self.active = worker
        self.jobs.add(worker)
        worker.finished.connect(self.finished_job)
        worker.start()

    def finished_job(self):
        job = self.sender()
        self.jobs.discard(job)
        job.deleteLater()
        if self.active is job:
            self.active = None
            if job.failed:
                self.fallback.emit()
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
