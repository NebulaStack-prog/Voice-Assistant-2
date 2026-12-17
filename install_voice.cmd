@echo off
setlocal
set "VOICE=%LOCALAPPDATA%\NESTIMS\NestyVoice"
set "NAME=irina"
set "MODEL_SHA=4b728cb782e535c3042df35a7f29c08a720e72ceb3ad681d5bc786db4011fadd"
set "CONFIG_SHA=f525573fbc96f2f8c07cb4a1299496bd1aee3b807c81a27f408a6a282310491f"
if /I "%~1"=="denis" (
    set "NAME=denis"
    set "MODEL_SHA=879bc365cb14d1380e3f5ed6044162ccf54c99f6161871569b7f830aec3ce841"
    set "CONFIG_SHA=5891b94580ae739a8cdc5d17591db6800333f85164d13599aca893883d99b9eb"
)
set "MODEL=ru_RU-%NAME%-medium"
set "PY=%VOICE%\Scripts\python.exe"
if exist "%PY%" goto engine
py -3.12 -m venv "%VOICE%" || goto failed
:engine
"%PY%" -I -c "import piper, importlib.metadata as m; raise SystemExit(m.version('piper-tts') != '1.3.0')" 2>nul
if not errorlevel 1 goto download
"%PY%" -m pip install piper-tts==1.3.0 || goto failed
:download
"%PY%" -I -m piper.download_voices --download-dir "%VOICE%\pending" --force-redownload %MODEL% || goto failed
"%PY%" -I -c "from hashlib import sha256; from pathlib import Path; import sys; f=Path(sys.argv[1]); sys.exit([sha256(p.read_bytes()).hexdigest() for p in (f,Path(str(f)+'.json'))]!=sys.argv[2:])" "%VOICE%\pending\%MODEL%.onnx" "%MODEL_SHA%" "%CONFIG_SHA%" || goto failed
if not exist "%VOICE%\voices" mkdir "%VOICE%\voices"
move /Y "%VOICE%\pending\%MODEL%.onnx.json" "%VOICE%\voices\" || goto failed
move /Y "%VOICE%\pending\%MODEL%.onnx" "%VOICE%\voices\" || goto failed
echo Ready. Select %NAME% in Nesty with F2.
if /I not "%~1"=="quiet" if /I not "%~2"=="quiet" pause
exit /b 0
:failed
echo Installation or checksum failed. Check Python 3.12 and internet connection.
if /I not "%~1"=="quiet" if /I not "%~2"=="quiet" pause
exit /b 1
