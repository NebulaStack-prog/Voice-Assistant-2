# Nesty – Voice Assistant 2

<p align="center">
  <img src="./VA2%20.png" alt="Nesty, the Voice Assistant 2 mascot" width="300">
</p>

> Write a line. Hear it run.

| Project Information | Details |
| --- | --- |
| Project ID | NS-027 |
| Direction | [Social](https://github.com/NebulaStack-prog/NebulaStack-Social) |
| Development Phase | Phase III |
| Version | MVP 0.1 on `main` · [Voice preview](https://github.com/NebulaStack-prog/Voice-Assistant-2/tree/feature/nlang-files) |
| Platform | Windows |
| Language | Python |
| Status | Testing |

> [Windows tests and build](https://github.com/NebulaStack-prog/Voice-Assistant-2/actions?query=branch%3Afeature%2Fnlang-files) · [Руководство на русском](https://github.com/NebulaStack-prog/Voice-Assistant-2/blob/feature/nlang-files/README.md)

## 📖 Overview

**Nesty** helps blind and low-vision learners write, run and debug their first programs. You can listen to a line of code, step through a loop and hear how a variable changes with each step.

Nesty is the first project in **NebulaStack Social**. Its interface, spoken guidance and voice commands are in Russian.

## 📋 Key Features

The [voice preview](https://github.com/NebulaStack-prog/Voice-Assistant-2/tree/feature/nlang-files) includes the following tools.

- **Nesty Academy** – guided lessons with spoken instructions and hands-on exercises.
- **Code editor** – write NLang or a learning subset of Python and inspect each step of a program.
- **Voice input** – give a command or dictate a line of code, then review it before inserting it.
- **Document reader** – listen to selected text or an entire TXT, Markdown, DOCX or text-based PDF file.
- **Live captions** – transcribe speech and save the transcript as a text file.
- **Display and speech settings** – choose larger text, a high-contrast editor or slower speech.

## 💻 Installation

### Voice preview

Use Git and Python 3.12 on Windows. Run these commands in PowerShell to install the preview in a separate folder.

```powershell
git clone --branch feature/nlang-files https://github.com/NebulaStack-prog/Voice-Assistant-2.git Nesty-Preview
Set-Location Nesty-Preview
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe prepare_voice.py
.\.venv\Scripts\python.exe main.py
```

The first voice setup downloads the Russian Vosk model. Speech recognition then runs locally. For spoken feedback, select an available Russian voice in Windows.

### Original prototype

The default branch contains the [original keyboard and speech prototype](./NESTY_AI_MVP/README.md). It reads code and results aloud. Microphone input and Nesty Academy are available in the voice preview.

## ⌨️ Getting Started

In the voice preview, press **Enter** to start the first lesson or **Ctrl+H** to return to it later. Press **F8** and say “Открой редактор”, or press **Ctrl+E**. Run the example with **Ctrl+R** and listen to the result with **Ctrl+Shift+L**.

| Shortcut | Action in the voice preview |
| --- | --- |
| Ctrl+H | Open Nesty Academy |
| Ctrl+E | Switch between Nesty and the editor |
| F8 | Listen for a command or toggle the microphone in captions |
| F9 | Dictate a line of code |
| Ctrl+R | Run the program |
| F7 | Step through the program |
| Ctrl+L | Read code or document text aloud |
| Ctrl+Shift+L | Read the result aloud |
| Ctrl+Shift+S | Stop speech |
| Ctrl+D | Open the document reader |
| Ctrl+M | Open live captions |
| F2 | Open settings |

## 🛠 Technology Stack

| Component | Technology |
| --- | --- |
| Desktop interface | Python · PySide6 |
| Speech output | Qt TextToSpeech |
| Voice input | Vosk · sounddevice |
| Document processing | pypdf · defusedxml |
| Windows build | GitHub Actions · PyInstaller |

## 📸 Screenshot

![Nesty home screen with the robot and buttons for emotions and the code editor](https://raw.githubusercontent.com/NebulaStack-prog/Voice-Assistant-2/1fe1212402c5d967254bda04b8eb69fff9db85e2/docs/nesty.png)

[Social](https://github.com/NebulaStack-prog/NebulaStack-Social) · [NESTIMS Hub](https://github.com/NebulaStack-prog/NebulaStack-Hub)

© NESTIMS
