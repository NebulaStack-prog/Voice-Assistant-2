import sys
from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QPlainTextEdit, QCheckBox
from PySide6.QtTextToSpeech import QTextToSpeech
from engine import run, Bandit

class Robot(QWidget):
    def __init__(self):
        super().__init__(); self.setMinimumHeight(190); self.state='ready'; self.blink=False
        self.timer=QTimer(self); self.timer.timeout.connect(self.flash); self.timer.start(3500)
    def flash(self):
        self.blink=True; self.update(); QTimer.singleShot(150,self.open_eyes)
    def open_eyes(self): self.blink=False; self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.translate(self.width()/2-90,5); p.scale(.75,.75); p.setPen(Qt.PenStyle.NoPen)
        def rect(x,y,w,h,r,c):
            p.setBrush(QColor(c)); p.drawRoundedRect(QRectF(x,y,w,h),r,r)
        for x in (82,127): rect(x,185,31,31,9,'#69717c')
        for x in (49,167): rect(x,130,24,60,10,'#69717c')
        rect(77,121,86,80,16,'#9299a4'); rect(103,143,34,8,4,{'ready':'#8ce9e8','ok':'#86efac','error':'#ff8888'}.get(self.state,'#8ce9e8'))
        rect(38,15,164,112,33,'#9299a4'); rect(49,26,142,90,25,'#10151f')
        for x in (79,141): rect(x,65 if self.blink else 51,20,5 if self.blink else 38,10,'#d9e5ff')

class Window(QWidget):
    def __init__(self):
        super().__init__(); self.setWindowTitle('NESTY AI — 0.2 — Language Update'); self.resize(760,780); self.agent=Bandit(); self.pending=None
        self.speech=QTextToSpeech(self); self.speech.setLocale(__import__('PySide6.QtCore',fromlist=['QLocale']).QLocale('ru_RU'))
        l=QVBoxLayout(self); self.robot=Robot(); l.addWidget(self.robot); self.status=QLabel('Готов к работе'); l.addWidget(self.status)
        self.editor=QPlainTextEdit('set s to 0\nset i to 1\nrepeat 10 times\n    add i to s\n    add 1 to i\nend repeat\nprint s'); self.editor.setAccessibleName('Редактор NLang'); self.editor.setTabChangesFocus(True); l.addWidget(QLabel('Код NLang')); l.addWidget(self.editor)
        self.output=QPlainTextEdit(); self.output.setReadOnly(True); self.output.setAccessibleName('Результат и диагностика'); l.addWidget(QLabel('Результат')); l.addWidget(self.output)
        self.auto=QCheckBox('Автоматическое озвучивание'); l.addWidget(self.auto); self.learn=QCheckBox('Адаптивные подсказки (RL)'); l.addWidget(self.learn)
        row=QHBoxLayout(); l.addLayout(row)
        for label, key, fn in [('Запуск','Ctrl+R',self.execute),('Читать код','Ctrl+L',lambda:self.say(self.editor.toPlainText())),('Читать результат','Ctrl+Shift+L',lambda:self.say(self.output.toPlainText())),('Стоп речи','Ctrl+Shift+S',self.speech.stop)]:
            b=QPushButton(label+' ('+key+')'); b.clicked.connect(fn); row.addWidget(b); QShortcut(QKeySequence(key),self,activated=fn)
        row=QHBoxLayout(); l.addLayout(row); self.feedback=[]
        for label,r in [('Не помогло',-1),('Помогло',1)]:
            b=QPushButton(label); b.clicked.connect(lambda checked=False,r=r:self.rate(r)); b.setEnabled(False); row.addWidget(b); self.feedback.append(b)
        self.learn.toggled.connect(lambda _:self.clear_rating()); self.editor.setFocus()
    def say(self,s):
        self.speech.stop(); self.speech.say(s)
    def clear_rating(self):
        self.pending=None
        for b in self.feedback: b.setEnabled(False)
    def rate(self,r):
        if self.pending is not None and self.learn.isChecked(): self.agent.update(self.pending,r); self.status.setText('Оценка учтена'); self.clear_rating()
    def execute(self):
        self.clear_rating()
        try: result=run(self.editor.toPlainText()); self.robot.state='ok'; self.status.setText('Выполнено'); result=result or 'Нет вывода'
        except ValueError as e:
            self.robot.state='error'; self.status.setText('Ошибка'); result=str(e)
            if self.learn.isChecked():
                self.pending=self.agent.choose(); result+='\n'+['Проверь указанную строку.','Проверь имена переменных и соответствие команд синтаксису NLang.','Пример: set x to 5; на следующей строке print x.'][self.pending]
                for b in self.feedback: b.setEnabled(True)
        self.robot.update(); self.output.setPlainText(result); self.output.setFocus()
        if self.auto.isChecked(): self.say(result)

if __name__=='__main__':
    app=QApplication(sys.argv); w=Window(); w.show(); sys.exit(app.exec())
