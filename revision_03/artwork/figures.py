"""Create the five article figures in numerical order. Outputs have embedded TrueType fonts."""
import argparse, csv, json
from pathlib import Path
import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch
import numpy as np
import pandas as pd
from itertools import groupby
import hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
R=ROOT/'revision_02'/'cross'
A=HERE.parent/'evidence'
J=HERE.parent/'joint'
wide=174/25.4
col=84/25.4
ink,graphite,slate,pale='#191919','#383838','#595959','#ECECEC'
mpl.rcParams.update({'font.family':'DejaVu Sans','font.size':8.5,'axes.labelsize':9,
 'axes.edgecolor':'#383838','axes.linewidth':.65,'axes.spines.top':False,
 'axes.spines.right':False,'axes.axisbelow':True,'xtick.labelsize':8.1,
 'ytick.labelsize':8.1,'legend.fontsize':8.1,'legend.frameon':False,
 'pdf.fonttype':42,'ps.fonttype':42,'hatch.linewidth':.55,'svg.fonttype':'none'})
def finish(f,num):
    file=OUT/('Fig%d.pdf'%num)
    f.savefig(file,metadata={'CreationDate':None,'ModDate':None})
    if num==3:f.savefig(OUT/'arrival.png',dpi=190)
    plt.close(f)
    print(file.name)
def panel(ax,letter):
    ax.text(.005,1.035,'('+letter+')',ha='left',va='bottom',fontweight='bold',transform=ax.transAxes,fontsize=9.0)
    ax.grid(axis='y',lw=.48,color='#CDCDCD')
def workflow():
    fig=plt.figure(figsize=(wide,2.33))
    ax=fig.add_axes((0,0,1,1),xlim=(0,495),ylim=(-12,157));ax.axis('off')
    def block(x,y,w,h,head,body,fill='#FFFFFF'):
        ax.add_patch(Rectangle((x,y),w,h,facecolor=fill,edgecolor=ink,lw=.8))
        ax.text(x+w/2,y+h-11,head,ha='center',va='center',weight='bold',color=ink,fontsize=8.7)
        ax.text(x+w/2,y+(h-18)/2,body,ha='center',va='center',fontsize=8.2,linespacing=1.2)
    def arrow(x,y,a,b,dashed=False):
        ax.add_patch(FancyArrowPatch((x,y),(a,b),arrowstyle='-|>',mutation_scale=9,connectionstyle='arc3',
            shrinkA=0,shrinkB=1,color=ink,lw=1,linestyle='--' if dashed else '-'))
    block(2,97,133,56,'Assembly record','Six cups, four orders\n284 picks, 16 sheets left',pale)
    block(164,97,151,56,'Information available','Opening order and quantities\nClock bins, capacity or both')
    block(344,97,149,56,'Feasible transfers','Earliest admissions\nLower and upper bounds',pale)
    block(2,3,133,60,'Reference allocation','Cup and sheet identities\nused only for evaluation','#F4F4F4')
    block(164,3,151,60,'Depletion records','All 32 subsets of five\nverified refill observations')
    block(344,3,149,60,'Traceability objectives','Exclude candidates (P)\nVerify links (N)\nRecover quantities (Q)',pale)
    arrow(135,125,164,125);arrow(315,125,344,125)
    arrow(68,97,68,63);arrow(239,63,239,97);arrow(419,97,419,63)
    ax.plot([68,68,419],[3,-8,-8],ls='--',lw=.9,color=ink)
    arrow(419,-8,419,3,True)
    finish(fig,1)
def matrix():
    df=pd.read_csv(ROOT/'runs/pilot.csv',dtype={'product':str})
    df=df[(df['mode']=='coarse')&(df['product']!='remainder')]
    assert len(df)==24 and sum(df.lo>0)==6 and sum(df.hi>0)==16
    fig,ax=plt.subplots(figsize=(col,2.29))
    fig.subplots_adjust(left=.15,bottom=.045,top=.84,right=.99)
    ax.set_xlim(0,4);ax.set_ylim(6,0)
    for row in df.itertuples():
        x=int(row.product)-1;y=int(row.lot)-1
        fill=ink if row.lo>0 else '#CDCDCD' if row.hi>0 else '#F4F4F4'
        ax.add_patch(Rectangle((x,y),1,1,edgecolor='white',lw=1.35,facecolor=fill))
        ax.text(x+.5,y+.5,('%d–%d'%(row.lo,row.hi)) if row.hi else '0',ha='center',va='center',
                color='white' if row.lo>0 else '#191919',fontsize=8.6,fontweight='bold' if row.lo>0 else 'normal')
    ax.set(xticks=np.arange(4)+.5,xticklabels=['C1','C2','C3','C4'],yticks=np.arange(6)+.5,yticklabels=['B%02d'%i for i in range(1,7)])
    ax.xaxis.tick_top();ax.tick_params(length=0,pad=4)
    for s in ax.spines.values():s.set_visible(False)
    finish(fig,2)
def timing():
    m=pd.read_csv(R/'minima.csv',dtype={'sets':str})
    m=m[(m.marker=='arrival')&(m.seconds==120)&(m.goal=='Q')].sort_values('phase')
    assert m.phase.tolist()==list(range(120)) and all('|' not in j for j in m.sets)
    q=pd.read_csv(A/'fixed_choices.csv').iloc[:5]
    assert q.adaptive.tolist()==[sum(m.k<=j) for j in range(5)]
    fig,(a,b)=plt.subplots(1,2,figsize=(wide,2.42))
    fig.subplots_adjust(left=.073,bottom=.208,top=.86,right=.978,wspace=.37)
    panel(a,'a');panel(b,'b');a.grid(False)
    for i in range(5):
        a.barh(4-i,120,left=0,height=.70,color='#EAEAEA')
        left=0
        for val,g in groupby(str(i+2) in label for label in m.sets):
            width=len(list(g))
            if val:a.barh(4-i,width,left=left,height=.70,color=ink)
            left+=width
    a.set(yticks=range(5),yticklabels=['B06','B05','B04','B03','B02'],xlim=(0,120),xticks=[0,30,60,90,120],xlabel='Clock offset (s)')
    a.tick_params(axis='y',length=0);a.spines['left'].set_visible(False)
    b.plot(q.budget,q.adaptive,'o-',color=graphite,lw=1.45,ms=4,label='Alignment known')
    b.plot(q.budget,q.fixed,'s--',color=slate,lw=1.4,ms=4,mfc='white',label='Fixed in advance')
    b.set(xlabel='Records available',ylabel='Offsets resolved',xticks=q.budget,yticks=[40,60,80,100,120],ylim=(30,128))
    b.annotate('91',(2,91),xytext=(1,-12),ha='center',textcoords='offset points',color=slate)
    b.legend(loc='lower right',borderpad=.08,handlelength=1.5)
    finish(fig,3)
def capacity():
    cap=pd.read_csv(R/'capacity_summary.csv').query('capacity<=100')
    cases=pd.read_csv(R/'cases.csv')
    cells=pd.read_csv(R/'bounds.csv')
    ids=cells[(cells.cup==3)&(cells.output==3)].set_index('rank_id').L
    joint=pd.read_csv(J/'joint_summary.csv')
    fig,(a,b,c)=plt.subplots(1,3,figsize=(wide,2.72))
    fig.subplots_adjust(left=.069,right=.979,wspace=.52,bottom=.32,top=.868)
    for ax,label in zip([a,b,c],'abc'):panel(ax,label)
    for g,colr,ls in [('Q',ink,'-'),('P',slate,'--'),('N',graphite,'-.')]:
        a.step(cap.capacity,cap[g],where='post',lw=1.45,color=colr,ls=ls,label=g,marker={'P':'s','N':'^','Q':'o'}[g],ms=3.8,mfc='white',markevery={'P':[7,22,32,42],'N':[2,5,11,24,37,47],'Q':[4,15,25,35,45]}[g])
    a.set(ylabel='Minimum records',xlim=(49,101),xticks=[50,65,80,95],ylim=(-.15,4.25),yticks=range(5))
    for mask,label,colr,ls,mk in [(6,'B03 and B04',ink,'-','o'),(2,'B03',slate,'--','s'),(0,'None',graphite,'-.','^')]:
        v=cases[(cases.marker=='order')&(cases['mask']==mask)&(cases.capacity<=60)].sort_values('capacity')
        b.plot(v.capacity,ids.loc[v.rank_id].to_numpy(),lw=1.3,ms=3,marker=mk,ls=ls,color=colr,label=label)
    b.set(ylabel='Minimum sheets',xlim=(49.5,60.5),xticks=[50,53,56,59],yticks=range(0,9,2),ylim=(-.4,8.5))
    for m,colr,ls,name in [('arrival',graphite,'-','Arrival'),('on_bed',slate,'--','Deposition')]:
        v=joint[(joint.marker==m)&(joint.seconds==300)&(joint.capacity<=60)&(joint.goal=='N')]
        c.step(v.capacity,v.k0,where='post',ls=ls,color=colr,lw=1.4,label=name,marker='o' if m=='arrival' else 's',mfc='white',ms=3.8,markevery=[0,2,4,6,8,10] if m=='arrival' else [1,3,4,6,8,10])
    c.set(ylabel='Offsets proving all links',xticks=[50,53,56,59],xlim=(49.6,60.4),yticks=[100,150,200,250,300],ylim=(96,310))
    for ax,n in zip([a,b,c],[3,2,1]):
        ax.set_xlabel('Capacity (sheets)')
        ax.legend(ncol=n,loc='upper center',bbox_to_anchor=(.5,-.338),handlelength=1.4,handletextpad=.35,columnspacing=.55,borderpad=0)
    finish(fig,4)
def rosters():
    spi=pd.read_csv(ROOT/'revision_01/field/projection.csv')
    aoi=pd.read_csv(ROOT/'revision_02/fields/aoi_bounds.csv')
    keys=['PFC','PF','PC','P']
    x=spi[(spi['query']=='Bad')&(spi.panel==1)]
    sites=[x[(x.group==(1 if 'F' in k else 8))&(x.component==int('C' in k))].possible_boards.sum() for k in keys]
    alerts=aoi[aoi.split=='total'].set_index('key').loc[keys,'possible'].tolist()
    assert sites==[432,432,2104,2104] and alerts==[432,432,582,1867]
    masks=pd.read_csv(A/'cylinder_comparison.csv',dtype={'digits':str}).set_index('digits')
    series=masks.groupby(['single_802','possible_132']).size()
    assert len(masks)==15 and series.value_counts().to_dict()=={1:7,2:4}
    fig,(a,b)=plt.subplots(1,2,figsize=(wide,2.68))
    fig.subplots_adjust(left=.072,right=.976,wspace=.43,bottom=.196,top=.872)
    panel(a,'a');panel(b,'b');a.grid(False)
    for dy,title,v,fc,hatch in [(-.18,'SPI',sites,graphite,''),(.18,'AOI',alerts,'white','////')]:
        bars=a.barh(np.arange(4)+dy,v,height=.315,color=fc,hatch=hatch,edgecolor=ink,linewidth=.62,label=title)
        a.bar_label(bars,labels=[f'{t:,}' for t in v],padding=2,fontsize=8.1)
    a.set(yticks=range(4),yticklabels=keys,xticks=[0,1000,2000],xticklabels=['0','1,000','2,000'],xlim=(0,2730),ylim=(3.55,-.54),xlabel='Candidate boards')
    a.grid(axis='x',lw=.5,color='#CDCDCD');a.legend(loc='upper right')
    b.set_xscale('log');ticks=[1,2,5,10,20,50,100]
    b.set(xlim=(.8,100),ylim=(0,910),yticks=[0,200,400,600,800],xticks=ticks,xticklabels=list(map(str,ticks)),xlabel='Mean candidates (802 queries)',ylabel='Joint candidates (132 parts)')
    b.minorticks_off()
    for (u,v),n in series.items():
        if n==2:b.scatter(u,v,s=73,facecolor='white',edgecolor=ink,lw=.78,zorder=2)
        b.scatter(u,v,s=18,color=graphite,zorder=3)
    for k,dx,dy,ha in [('2346',-1,12,'left'),('1346',0,13,'center'),('1234',9,-1,'left'),('1256',1,-13,'right')]:
        row=masks.loc[k];b.annotate(k,(row.single_802,row.possible_132),xytext=(dx,dy),textcoords='offset points',ha=ha,color=ink,fontsize=8.2)
    finish(fig,5)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    OUT=parser.parse_args().directory
    OUT.mkdir(parents=True,exist_ok=True)
    workflow();matrix();timing();capacity();rosters()
