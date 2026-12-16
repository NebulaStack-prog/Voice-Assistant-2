@echo off
setlocal
set "VOICE=%LOCALAPPDATA%\NESTIMS\NestyVoice"
py -3.12 -m venv "%VOICE%" || goto failed
set "PY=%VOICE%\Scripts\python.exe"
"%PY%" -m pip install piper-tts==1.3.0 || goto failed
"%PY%" -I -m piper.download_voices --download-dir "%VOICE%\pending" --force-redownload ru_RU-irina-medium || goto failed
"%PY%" -I -c "from hashlib import sha256; from pathlib import Path; import sys; f=Path(sys.argv[1]); sys.exit(0 if [sha256(p.read_bytes()).hexdigest() for p in (f,Path(str(f)+'.json'))]==['4b728cb782e535c3042df35a7f29c08a720e72ceb3ad681d5bc786db4011fadd','f525573fbc96f2f8c07cb4a1299496bd1aee3b807c81a27f408a6a282310491f'] else 1)" "%VOICE%\pending\ru_RU-irina-medium.onnx" || goto failed
if not exist "%VOICE%\voices" mkdir "%VOICE%\voices"
move /Y "%VOICE%\pending\ru_RU-irina-medium.onnx.json" "%VOICE%\voices\" || goto failed
move /Y "%VOICE%\pending\ru_RU-irina-medium.onnx" "%VOICE%\voices\" || goto failed
echo Ready. Select Irina in Nesty with F2.
if /I not "%~1"=="quiet" pause
exit /b 0
:failed
echo Installation or checksum failed. Check Python 3.12 and internet connection.
if /I not "%~1"=="quiet" pause
exit /b 1
