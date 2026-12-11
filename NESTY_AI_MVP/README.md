# NESTY AI — Voice Assistant II
Технический MVP 0.1 для Windows. Python 3.11–3.12.

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```
Ctrl+R — запуск; Ctrl+L — чтение кода; Ctrl+Shift+L — чтение результата; Ctrl+Shift+S — остановка речи. Tab — переход между элементами. Синтез речи зависит от доступных голосов Windows/Qt. RL включается добровольно и хранит оценки только в текущем сеансе. Поддерживаются set, add, print, repeat/end repeat, целые числа и переменные. Нет eval/exec, файловых или сетевых команд языка. Лимиты: 200 строк, 10000 операций. Голосовой ввод и LLM пока отсутствуют. NVDA и Windows требуют отдельной проверки.
