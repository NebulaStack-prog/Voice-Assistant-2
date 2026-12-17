# Nesty · Voice Assistant 2

<p align="center"><img src="assets/VA2.png" width="210" alt="Nesty mascot"></p>

> Write a line. Hear it run.

**Nesty** helps blind and low-vision students learn programming with a keyboard, spoken feedback and an interactive course map. Step through a loop, listen to changes in variables, then go back one step to hear what changed.

[Руководство на русском](docs/guide.md) · [Windows builds](https://github.com/NebulaStack-prog/Voice-Assistant-2/actions/workflows/ci.yml?query=branch%3Amain) · [Testing](docs/testing.md)

| Project Information | Details |
| --- | --- |
| Project ID | NS-027 |
| Direction | [NebulaStack Social](https://github.com/NebulaStack-prog/NebulaStack-Social) |
| Development Phase | Phase III |
| Version | 0.4 preview |
| Platform | Windows x64 · Russian interface |
| Status | Testing |

## Academy

Press **Ctrl+T** to open the map. Press **Enter** to resume or choose any of the 20 sections. All 175 exercises work without a microphone. The editor supports NLang and a restricted educational subset of Python.

![Course map with section navigation and numbered lesson buttons](docs/course.png)

| Key | Action |
| --- | --- |
| Alt+1 / Alt+2 | Focus sections or exercises on the map |
| Arrows / Enter | Select and open a lesson |
| Ctrl+Enter | Check the answer or advance |
| Esc | Step back from lesson to exercises, sections, then home |
| F11 | Expand or restore the course window |
| Ctrl+E | Open the editor from the home screen |
| F7 / Alt+F7 | Step forward or back through code |
| Ctrl+Shift+S / Ctrl+Shift+M | Stop speech or toggle built-in narration |
| F2 | Adjust accessibility, voice and display settings |

## Install

Download the installer artifact from a successful Windows build while signed into GitHub. Extract the ZIP and run `Nesty-Setup.exe`. This preview installer is unsigned. The optional microphone component uses local Russian speech recognition. Test screen reader compatibility on your device before classroom use.

## Run from source

In PowerShell, from the repository root with Python 3.12 installed, run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

For voice input, run `.\.venv\Scripts\python.exe prepare_voice.py` once. To install offline, place `vosk-model-small-ru-0.22.zip` beside the script first. The installer checks the archive checksum.

Run tests with `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.

## Source guide

| Location | Purpose |
| --- | --- |
| [main.py](main.py) | Start the application |
| [nesty/window.py](nesty/window.py) | Main window and application lifecycle |
| [academy](nesty/academy) | Course map, lessons, assessment and progress |
| [editor](nesty/editor) | Editor, interpreter and step history |
| [audio](nesty/audio) | Voice settings, speech, recognition and commands |
| [ui](nesty/ui) | Accessibility, reader and mascot |
| [core](nesty/core) | Profiles, documents, diagnostics and optional integrations |
| [lessons](lessons) | Example classroom assignments |

[Reference](docs/reference.md) · [Changelog](CHANGELOG.md) · [NESTIMS Hub](https://github.com/NebulaStack-prog/NebulaStack-Hub)

© NESTIMS
