# Nesty – Voice Assistant 2

<img src="VA2.jpg" width="200" alt="Nesty emblem">

> Write a line. Hear it run.

| Project Information | Details |
|---|---|
| Project ID | NS-027 |
| Direction | Social |
| Development Phase | Phase III |
| Version | v0.5.0 MVP |
| Platform | Windows x64 |
| Language | Python |
| Status | Testing |

## 📖 Overview

**Nesty** is a Russian-language desktop application that helps blind and low-vision students learn programming. It is the first project in the Social branch of the NESTIMS ecosystem.

Students can open a lesson, write a loop and step through it with the keyboard. Nesty reads the code aloud and announces changes to variables. If a value looks unexpected, the student can step back and listen to the previous state.

Open **Courses** with **Ctrl+T** and use the selector at the top (**Alt+0**) to switch between computer science and **Server on a Phone**. The second course simulates eight steps in Termux on Android, from preparing a web page to checking the server log and stopping the process. It opens no network ports.

## 📋 Key Features

- **Nesty Academy** – 175 exercises across 20 sections with a course map, saved progress and drafts

- **Code editor** – NLang with step-by-step execution

- **Spoken feedback** – Windows voices and two optional offline Piper voices, Denis and Irina

- **Voice input** – local recognition of Russian commands and dictation with Vosk

- **Accessibility** – keyboard navigation, adjustable text size, contrast and speech rate

- **Classroom tools** – student profiles, custom assignments and progress reports

## 🖥 Interface

Press **Ctrl+T** on the home screen and **Enter** to resume the selected course. All exercises can be completed without a microphone.

| Key | Action |
|---|---|
| Ctrl+U | Start five adaptive exercises on the computer science map |
| Alt+0 | Open course icons, choose with arrows and confirm with Enter |
| F1 / F6 | Read the full computer science task or its theory |
| Alt+1 / Alt+2 | Focus sections or exercises on the map |
| Arrows / Enter | Select and open a section or exercise |
| Ctrl+Enter | Check the answer or advance |
| Esc | Step back from lesson to exercises, sections, then home |
| Ctrl+F1 | Search keyboard shortcuts and voice commands |
| Ctrl+E | Open the editor from the home screen |
| F7 / Alt+F7 | Step forward or back through code |
| Ctrl+Shift+S / Ctrl+Shift+M | Stop speech or toggle built-in narration |
| F2 | Adjust accessibility, voice and display settings |

## 🗂 Architecture

| Module | Purpose |
|---|---|
| [main.py](main.py) | Start the application |
| [nesty/window.py](nesty/window.py) | Main window and application lifecycle |
| [academy](nesty/academy) | Course map, lessons, assessment and progress |
| [editor](nesty/editor) | Editor, interpreter and step history |
| [audio](nesty/audio) | Voice settings, speech, recognition and commands |
| [ui](nesty/ui) | Accessibility, reader and mascot |
| [core](nesty/core) | Profiles, documents, diagnostics and optional integrations |
| [rl](nesty/rl) | Local practice policies and per-profile learning |
| [research](research/study.md) | Reproducible simulations, charts and limitations |
| [lessons](lessons) | Example classroom assignments |

## 🛠 Technology Stack

| Technology | Purpose |
|---|---|
| Python / PySide6 | Desktop interface and application logic |
| Qt TextToSpeech / Piper | System and neural speech synthesis |
| Vosk / sounddevice | Offline speech recognition and audio streaming |
| PyInstaller / Inno Setup | Windows packaging and installation |
| GitHub Actions | Automated tests and Windows builds |

## 💾 Installation

### Windows installer

1. Sign in to GitHub and open a successful Windows build.
2. Download the **Nesty-0.5-Windows-x64** artifact and extract the ZIP archive.
3. Run `Nesty-Setup.exe`. Select the microphone component if you want voice input.

The preview installer is unsigned. Check compatibility with your screen reader before classroom use.

### Run from source

Open PowerShell in the repository root with Python 3.12 installed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

### Optional voices and microphone

Press **F2** and open **Выбор и настройка голоса**. Choose **Установить Дениса** or **Установить Ирину**. After installation, select the voice and press **Прослушать** to hear a sample. Both voices can be installed together. Setup requires Python 3.12 and an internet connection. Speech synthesis runs locally.

For microphone input when running from source, run `.\.venv\Scripts\python.exe prepare_voice.py` once. For offline setup, place `vosk-model-small-ru-0.22.zip` beside the script first. The script verifies the archive checksum.

## 📸 Screenshots

![Server on a Phone course map and first lesson](docs/phone.png)

![Nesty Academy with the course picker closed and open](docs/course.png)

© NESTIMS
