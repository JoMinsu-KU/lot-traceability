from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'runs'; P=ROOT/'manuscript'
P.mkdir(exist_ok=True)
plt.rcParams.update({'font.size':10.7,'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
navy='#19465a'; teal='#157a76'; amber='#d8a65a'
df=pd.read_csv(D/'pilot.csv')
df=df[(df['mode']=='coarse')&(df['product']!='remainder')].copy()
df['product']=df['product'].astype(int)
fig,ax=plt.subplots(figsize=(3.42,2.92))
category=np.where(df.lo>0,2,np.where(df.hi>0,1,0)).reshape(6,4)
ax.imshow(category,cmap=ListedColormap(['#f0f1ef','#f6dfb7','#c1e0db']),vmin=0,vmax=2,aspect='auto')
for row in df.itertuples():
    s='0' if row.hi==0 else (str(row.lo) if row.lo==row.hi else f'{row.lo}–{row.hi}')
    ax.text(row.product-1,row.lot-1,s,ha='center',va='center',color='#172c32',fontsize=10.4)
ax.set_xticks(range(4),['C1','C2','C3','C4']);ax.xaxis.tick_top()
ax.set_yticks(range(6),[f'B{i:02d}' for i in range(1,7)])
ax.tick_params(length=0,pad=5)
ax.set_xticks(np.arange(-.5,4,1),minor=True);ax.set_yticks(np.arange(-.5,6,1),minor=True)
ax.grid(which='minor',color='white',linewidth=1.8);ax.tick_params(which='minor',length=0)
for spine in ax.spines.values():spine.set_visible(False)
fig.tight_layout(pad=.6);fig.savefig(P/'Fig1.pdf',bbox_inches='tight');plt.close(fig)

design=pd.read_csv(D/'periods.csv').iloc[:-1]
heat=design.pivot(index='cup',columns='product',values='excess')
fig,axes=plt.subplots(1,2,figsize=(7.05,2.9),gridspec_kw={'width_ratios':[1,1.2]},layout='constrained')
im=axes[0].imshow(heat,origin='lower',extent=[8.5,38.5,8.5,38.5],cmap='cividis',aspect='equal',interpolation='none')
axes[0].set(xlabel='Pieces per product',ylabel='Pieces per cup',xticks=[9,18,28,38],yticks=[9,18,28,38]);cb=fig.colorbar(im,ax=axes[0],shrink=.84);cb.set_ticks([0,300,600]);axes[0].set_title('(a) Excess possible links',loc='left',fontsize=10.7)
ret=pd.read_csv(D/'retention.csv');ret=ret[~ret['case'].isin(['archive','50x71'])]
stats=ret.groupby('k').mean(numeric_only=True)
for var,color,mark,lab in [('random_mean','#866327','^','Random'),('even','#667985','s','Even spacing'),('optimal',teal,'o','Optimal')]:
    axes[1].plot(stats.index,stats[var],c=color,marker=mark,ms=4,label=lab,lw=1.4)
axes[1].axhline(stats.actual.iloc[0],linestyle=':',color='#314e4e',label='ID reference')
axes[1].legend(frameon=False,fontsize=10.2)
axes[1].set(xlabel='Verified empty records retained',ylabel='Mean possible links',xticks=[0,4,8,15,22,29])
axes[1].set_title('(b) 24 variable-size schedules',loc='left',fontsize=10.7);axes[1].grid(axis='y',alpha=.2)
fig.savefig(P/'Fig2.pdf',bbox_inches='tight');plt.close(fig)

cap=pd.read_csv(D/'capacity.csv').dropna(subset=['width'])
fig,axes=plt.subplots(2,1,figsize=(3.45,3.05),sharex=True,layout='constrained',gridspec_kw={'height_ratios':[1,1.05]})
axes[0].step(cap.capacity,cap.possible,where='post',color=teal,label='Possible',lw=1.5)
axes[0].step(cap.capacity,cap.necessary,where='post',color='#8d611e',linestyle='--',label='Required')
axes[0].set(ylabel='Links',yticks=[6,9,12,16]);axes[0].legend(frameon=False,fontsize=10.2,ncol=1,loc='center right',labelspacing=.12,handlelength=1.1)
axes[1].plot(cap.capacity,cap.width,c=navy);axes[1].set(xlabel='Assumed tray capacity (pieces)',ylabel='Total width\n(pieces)',yticks=[0,150,300],xticks=[50,60,70,80,90,100])
for ax in axes:ax.grid(axis='y',alpha=.15)
fig.savefig(P/'Fig3.pdf',bbox_inches='tight');plt.close(fig)

