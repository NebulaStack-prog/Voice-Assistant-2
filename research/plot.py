"""Optional plots. Only this script requires matplotlib."""
from pathlib import Path
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

folder = Path("research/output")
results = json.loads((folder/"results.json").read_text())
reward = json.loads((folder/"reward.json").read_text())
names = dict(random="Случайно", sequential="По порядку", nesty="Nesty · правила",
             matched="Случайно из кандидатов", epsilon="ε-жадный", ucb="UCB",
             thompson="Томпсон", context="Контекстный UCB", q="Q-learning")
navy, teal, purple, gold = "#13233c", "#00776c", "#5445ad", "#b7470c"
plt.rcParams.update({"font.size":11, "text.color":navy, "axes.labelcolor":navy,
                     "xtick.color":navy, "ytick.color":navy, "axes.spines.top":False,
                     "axes.spines.right":False, "axes.spines.left":False, "axes.spines.bottom":False})
fig, (ax, bx) = plt.subplots(1,2,figsize=(13,5.3),layout="constrained")
ev = results["evaluation"]
for i,k in enumerate(sorted(ev,key=lambda k:ev[k]["retention"])):
    score = 100*ev[k]["retention"]
    ax.barh(names[k],score,height=.68,color=teal if k=="sequential" else purple if k=="q" else "#7092ac")
    ax.text(score+1,i,f"{score:.1f}",va="center")
ax.set_xlim(0,68)
ax.set_title("Знания после перерыва, %",loc="left",weight="bold")
for k,c in [("sequential",teal),("matched",gold),("q",purple),("nesty",navy)]:
    y = [v*100 for v in results["curves"][k]]
    bx.plot(range(10),y[:-1],label=names[k],color=c,marker="o",ms=4)
    bx.plot([9,16], y[-2:], color=c,ls="--",marker="o",ms=4)
bx.set_xticks([0,3,6,9,16])
bx.set_xlabel("День эксперимента")
bx.set_title("Средний навык по четырём разделам, %",loc="left",weight="bold")
bx.axvspan(9,16,color="#eef3f8",zorder=-1)
bx.text(12.5,26,"Без занятий",ha="center")
bx.legend(loc="upper left",fontsize=9,frameon=False)
bx.set_ylim(20,93)
bx.grid(axis="y",alpha=.22)
fig.suptitle(f"NESTY    /    Симуляция    •    {results['count']-results['selection_count']} контрольных профилей",weight="bold")
fig.savefig(folder/"learning.png",dpi=135)
fig, axes = plt.subplots(1,3,figsize=(12,3.8),layout="constrained")
for ax,key,title in zip(axes,("unique","accuracy","retention"),("Разных заданий из 45","Верных ответов, %","Навык через неделю, %")):
    scale = 1 if key=="unique" else 100
    values = [reward[key][k]*scale for k in ("original","novelty")]
    bars = ax.bar(["За ответ","За ответ и новизну"],values,width=.56,color=(purple,teal))
    ax.set_ylim(0,45 if scale==1 else 100)
    ax.bar_label(bars,fmt="%.1f",padding=5,weight="bold")
    ax.set_title(title,weight="bold")
    ax.tick_params(axis="x", labelsize=10)
fig.suptitle("NESTY    /    Две награды Q-learning    •    1 000 новых виртуальных учеников",weight="bold")
fig.savefig(folder/"reward.png",dpi=135)
