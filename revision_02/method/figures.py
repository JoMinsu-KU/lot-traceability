"""Two vector illustrations of the stator results. No random numbers."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np,pandas as pd
from matplotlib.colors import ListedColormap
D=Path(__file__).resolve().parents[1];C=D/'cross';O=D/'manuscript'
O.mkdir(exist_ok=True)
navy='#18475c';teal='#167c76';rust='#a65726';pale='#e8eff0'
plt.rcParams.update({'pdf.fonttype':42,'font.size':10.5,'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold','axes.titlesize':10.7})
def finish(fig,i):
    fig.savefig(O/f'Fig{i}.pdf',metadata={'CreationDate':None,'ModDate':None},bbox_inches='tight',pad_inches=.04)
    plt.close(fig)
m=pd.read_csv(C/'minima.csv',dtype={'sets':str})
m=m[(m.marker=='arrival')&(m.seconds==120)&(m.goal=='Q')].sort_values('phase')
assert m.phase.tolist()==list(range(120)) and all('|' not in j for j in m.sets)
A=np.array([[str(i) in a for a in m.sets] for i in range(2,7)],dtype=int)
assert A.sum(axis=1).tolist()==[17,17,0,17,18]
f=pd.read_csv(C/'fixed.csv')
f=f[(f.marker=='arrival')&(f.seconds==120)&(f.goal=='Q')]
fixed=f.groupby('k').success.max().to_numpy()[:5]
after=np.array([(m.k<=k).sum() for k in range(5)])
assert list(fixed)==[56,74,91,103,120] and list(after)==[56,115,120,120,120]
fig,(a,b)=plt.subplots(1,2,figsize=(7.05,2.74),gridspec_kw=dict(width_ratios=[1.05,1]),layout='constrained')
a.set_title('(a) Evidence for exact counts',loc='left')
for i,row in enumerate(A):
    for col in [0,1]:
        starts=np.diff(np.r_[0,(row==col).astype(int),0])
        for j,k in zip(np.flatnonzero(starts==1),np.flatnonzero(starts==-1)):
            a.barh(4-i,k-j,left=j,color=[pale,teal][col],height=.78)
a.set(yticks=range(5),yticklabels=['B06','B05','B04','B03','B02'],xlim=(0,120),xticks=[0,30,60,90,120],xlabel='Clock offset (s)')
a.tick_params(axis='y',length=0);a.spines['left'].set_visible(False)
b.set_title('(b) Offsets with exact counts',loc='left')
x=np.arange(5)
b.plot(x,after,'o-',color=teal,label='After export',lw=1.8,ms=5)
b.plot(x,fixed,'s--',color=rust,label='Fixed set',lw=1.8,ms=4)
b.annotate('91',xy=(2,91),xytext=(1.81,79),color=rust)
b.set(xlabel='Observation budget',xticks=x,ylim=(39,129),yticks=[40,60,80,100,120])
b.grid(axis='y',alpha=.18);b.legend(loc='lower right',fontsize=9.7,frameon=False,handlelength=1.6)
finish(fig,2)
cap=pd.read_csv(C/'capacity_summary.csv').query('capacity<=100')
z=pd.read_csv(C/'cases.csv',dtype={'before':str})
cells=pd.read_csv(C/'bounds.csv')
def lows(i,j,mask=0):
    v=z[(z.marker=='order')&(z['mask']==mask)&(z.capacity<=100)].sort_values('capacity')
    lookup=cells[(cells.cup==i)&(cells.output==j)].set_index('rank_id').L
    return lookup.loc[v.rank_id].to_numpy()
fig,(a,b)=plt.subplots(1,2,figsize=(7.05,2.94),layout='constrained')
a.set_title('(a) Minimum observations',loc='left')
for label,c,sty,name in [('Q',navy,'-','Exact counts'),('P',teal,'--','Exclude extras'),('N',rust,'-.','Prove links')]:
    x=cap.capacity;y=cap[label]
    a.step(x,y,where='post',color=c,linestyle=sty,lw=2,label=name)
a.set(xlim=(49,101),ylim=(-.2,4.3),yticks=range(5),xlabel='Assumed capacity (sheets)')
a.legend(loc='lower right',framealpha=.96,edgecolor='none',fontsize=9.1,handlelength=1.7,borderpad=.25)
b.set_title('(b) B03 sheets required in C3',loc='left')
for mask,lab,col,sty in [(0,'None',rust,'-.'),(2,'Before B03',teal,'--'),(6,'B03 and B04',navy,'-')]:
    b.plot(range(50,61),lows(3,3,mask)[:11],color=col,marker='o',ms=3.3,lw=1.5,label=lab,ls=sty)
b.set(xticks=range(50,61,2),xlim=(49.7,60.3),ylim=(-.4,9),yticks=range(0,9,2),xlabel='Assumed capacity (sheets)')
b.legend(fontsize=8.9,loc='center right',framealpha=.94,edgecolor='none',handlelength=1.6,borderpad=.15)
for ax in (a,b):ax.grid(axis='y',alpha=.16)
finish(fig,3)

