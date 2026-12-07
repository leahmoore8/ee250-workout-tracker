"""Editable vector overview for the EE250 demo. AI assistance: OpenAI Codex."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Circle
O=Path(__file__).resolve().parent
ink='#303344';muted='#626477';purple='#6d56a0';blue='#295494';coral='#ff7651';pink='#d2528d'
plt.rcParams['svg.fonttype']='none'
fig,ax=plt.subplots(figsize=(16,9));fig.subplots_adjust(0,0,1,1);ax.set(xlim=(0,1600),ylim=(900,0));ax.axis('off');fig.patch.set_facecolor('white')
def txt(x,y,t,size=16,color=ink,bold=False,ha='center'):
 ax.text(x,y,t,fontsize=size,color=color,weight='bold' if bold else 'normal',ha=ha,va='center',linespacing=1.6)
def box(x,y,w,h,color,fill='white',lw=2):
 ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size=20',edgecolor=color,facecolor=fill,lw=lw))
def arrow(a,b,color=blue,both=False):
 ax.add_patch(FancyArrowPatch(a,b,arrowstyle='<->' if both else '-|>',mutation_scale=18,color=color,lw=2.6))
def pulse(x,y,color):
 ax.plot([x-32,x-15,x-7,x,x+9,x+16,x+32],[y,y,y-10,y+17,y-21,y,y],color=color,lw=3)
def screen(x,y,color):
 box(x-43,y-28,86,56,color,lw=2);ax.plot([x,x],[y+28,y+40],color=color,lw=2);ax.plot([x-22,x+22],[y+40,y+40],color=color,lw=2)
txt(70,55,'SET - WORKOUT TRACKER',13,purple,True,'left');txt(70,104,'Sense. Count. Display.',32,ink,True,'left')
box(40,175,520,590,'#eee9f5','#f6f3fa',0);box(600,175,960,590,'#edf2f8','#f2f5fa',0)
txt(70,207,'WEARABLE',13,purple,True,'left');txt(630,207,'LAPTOP',13,blue,True,'left')
# Physical sensors and microcontroller
box(70,260,190,145,purple);pulse(165,300,purple);txt(165,342,'Motion',19,ink,True);txt(165,375,'MPU6050',13,muted)
box(70,440,190,145,pink);ax.add_patch(Circle((165,477),16,color=pink));txt(165,520,'Pulse signal',19,ink,True);txt(165,555,'MAX30102',13,muted)
box(330,335,190,170,purple);ax.add_patch(Rectangle((406,365),38,38,facecolor='#eee9f5',edgecolor=purple,lw=2))
for d in (374,384,394):
 ax.plot([397,406],[d,d],color=purple,lw=2);ax.plot([444,453],[d,d],color=purple,lw=2)
txt(425,438,'ESP32-S3',19,ink,True);txt(425,476,'Acquire · 50 Hz',13,muted)
arrow((260,332),(330,380),purple);arrow((260,505),(330,461),pink);txt(292,420,'I²C',12,muted)
# Main forward link
arrow((520,420),(680,420),blue);txt(600,385,'USB',13,blue,True)
# Host processing: readable central block
box(680,290,465,240,blue)
txt(912,327,'Python + MQTT',22,ink,True)
for x,label,color in [(755,'Bridge',purple),(912,'Broker',blue),(1067,'Tracker',coral)]:
 ax.add_patch(Circle((x,390),22,facecolor=color,edgecolor='none'));txt(x,390,{'Bridge':'1','Broker':'2','Tracker':'3'}[label],16,'white',True);txt(x,436,label,14,ink,True)
arrow((787,390),(880,390),blue);arrow((944,390),(1035,390),blue)
txt(912,489,'Reps · sets · rest · HR estimate*',15,muted)
# Visible output
arrow((1145,420),(1230,420),blue);box(1230,310,280,220,coral);screen(1370,370,coral);txt(1370,449,'Live dashboard',20,ink,True);txt(1370,489,'View · start · end workout',14,muted)
# Recording and return path
box(775,595,280,125,blue);txt(915,635,'Saved recordings',19,ink,True);txt(915,676,'Raw IMU + PPG · labels',14,muted);arrow((912,530),(912,595),blue)
box(330,595,190,125,purple);txt(425,635,'Wrist OLED',18,ink,True);txt(425,676,'Reps · rest · HR*',13,muted);arrow((425,505),(425,595),purple)
# Return metrics travel back over USB, then existing I2C to OLED.
ax.plot([680,600,600,520],[490,490,550,550],color=purple,lw=2.6);arrow((520,550),(490,505),purple)
txt(628,580,'Live metrics',12,purple)
txt(70,814,'* HR averages accepted estimates; the last average is retained when fresh estimates are unavailable.',14,muted,ha='left')
txt(70,852,'I²C connects the wearable components. USB links the wearable and laptop. MQTT runs locally.',12,muted,ha='left')
for ext in ('pdf','svg','png'):fig.savefig(O/f'system_overview.{ext}',dpi=180,facecolor='white')
