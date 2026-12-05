"""Editable visual architecture diagram. AI assistance: OpenAI Codex."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle, Rectangle
O=Path(__file__).resolve().parent
C=['#ff7651','#f25d71','#d2528d','#6d56a0','#295494','#a4529d'];ink='#303344';muted='#626477'
plt.rcParams['svg.fonttype']='none'
fig,ax=plt.subplots(figsize=(16,10));fig.subplots_adjust(0,0,1,1);fig.patch.set_facecolor('#fcfafc');ax.set(xlim=(0,1600),ylim=(1000,0));ax.axis('off')
def text(x,y,s,size=15,color=ink,bold=False,ha='center'):
 ax.text(x,y,s,ha=ha,va='top',fontsize=size,color=color,weight='bold' if bold else 'normal',linespacing=1.4)
def card(x,y,w,h,color):
 ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size=20',facecolor='white',edgecolor=color,lw=1.6))
def arrow(x1,y1,x2,y2,c=C[4]):
 ax.add_patch(FancyArrowPatch((x1,y1),(x2,y2),arrowstyle='-|>',mutation_scale=18,color=c,lw=2.8))
def pulse(x,y,c):
 ax.plot([x-36,x-22,x-13,x-4,x+5,x+13,x+22,x+36],[y,y,y-10,y+18,y-26,y,y,y],c=c,lw=3)
def chip(x,y):
 ax.add_patch(Rectangle((x-27,y-27),54,54,facecolor='#f0edf6',edgecolor=C[3],lw=2))
 for d in [-18,0,18]:
  for sign in [-1,1]:ax.plot([x+sign*27,x+sign*38],[y+d,y+d],c=C[3],lw=2);ax.plot([x+d,x+d],[y+sign*27,y+sign*38],c=C[3],lw=2)
def screen(x,y,c):
 ax.add_patch(FancyBboxPatch((x-50,y-32),100,64,boxstyle='round,pad=0,rounding_size=6',facecolor='white',edgecolor=c,lw=2))
 ax.plot([x,x],[y+32,y+45],c=c,lw=2);ax.plot([x-24,x+24],[y+45,y+45],c=c,lw=2)
text(65,35,'EE 250  /  HOW IT WORKS',13,C[3],True,'left');text(65,78,'Your workout, from wrist to screen',30,ink,True,'left')
text(65,132,'Measure  →  Interpret  →  Display',17,muted,False,'left')
# Two territories
ax.add_patch(FancyBboxPatch((40,200),590,590,boxstyle='round,pad=0,rounding_size=24',facecolor='#f0edf6',edgecolor='none'))
ax.add_patch(FancyBboxPatch((660,200),900,590,boxstyle='round,pad=0,rounding_size=24',facecolor='#edf2f8',edgecolor='none'))
text(65,222,'ON YOUR WRIST',13,C[3],True,'left');text(690,222,'ON YOUR LAPTOP',13,C[4],True,'left')
# sensors
card(65,290,220,135,C[3]);pulse(175,326,C[3]);text(175,353,'Motion sensor',17,ink,True);text(175,385,'MPU6050 · 6 axes',12,muted)
card(65,460,220,135,C[2]);ax.add_patch(Circle((175,493),15,facecolor=C[2],edgecolor='none'));ax.add_patch(Circle((175,493),27,fill=False,edgecolor=C[2],lw=1.5));text(175,527,'Optical sensor',17,ink,True);text(175,558,'MAX30102 · red + infrared',11.5,muted)
# firmware
card(355,330,235,250,C[3]);chip(472,385);text(472,442,'ESP32-S3',20,ink,True);text(472,484,'Collects sensor data\nChecks for faults',14,muted)
arrow(285,365,355,400,C[3]);arrow(285,520,355,490,C[3]);text(315,429,'I²C',12,C[3],True)
# host bridge
card(715,300,260,300,C[0]);pulse(845,350,C[0]);text(845,396,'Python bridge',20,ink,True);text(845,441,'Receives USB data\nEstimates pulse*\nRejects poor signals',15,muted);text(845,550,'*Experimental HR',12,C[2],True)
arrow(590,440,715,440);text(651,405,'USB',13,C[4],True)
# broker and dashboard
card(1040,330,185,250,C[4]);
for xx,yy in [(1100,385),(1160,385),(1130,426)]:ax.add_patch(Circle((xx,yy),9,facecolor=C[4],edgecolor='none'))
ax.plot([1100,1160,1130,1100],[385,385,426,385],color=C[4],lw=2)
text(1132,465,'MQTT',20,ink,True);text(1132,510,'Routes messages',12,muted)
arrow(975,440,1040,440)
card(1290,300,240,300,C[5]);screen(1410,355,C[5]);text(1410,420,'Dashboard',20,ink,True);text(1410,466,'Counts reps + sets\nTracks rest\nShows HR status',14,muted)
arrow(1225,440,1290,440)
# OLED return path
card(355,650,235,110,C[5]);text(472,668,'Wrist display',17,ink,True);text(472,705,'Reps · set · rest\nHR: -- until validated',12,muted)
ax.plot([1410,1410,472],[600,625,625],c=C[0],lw=2.8);arrow(472,625,472,650,C[0]);text(1000,641,'DISPLAY UPDATES BACK TO YOUR WRIST',12,C[0],True)
text(1095,680,'Dashboard → MQTT → bridge → USB → ESP32 → OLED',12,muted)
text(1095,722,'No new data?  Show offline / unavailable.',14,C[1],True)
text(65,656,'Shared I²C wiring',12,C[3],True,'left');text(65,686,'SDA 8 · SCL 9\n3.3 V · GND\nSensors: ~50 Hz',12,muted,False,'left')
# supporting lane
card(40,820,740,110,'#ddd7e4');text(65,839,'RECORD & REPLAY',12,C[4],True,'left');text(65,871,'CSV files → plots / analysis / hardware-free demos',16,ink,False,'left')
card(810,820,750,110,'#ddd7e4');text(835,839,'CURRENT STATUS',12,C[2],True,'left');text(835,871,'Laptop flow tested · Hardware stability + real HR still pending',13,ink,False,'left')
text(65,963,'Blue: sensor data     Coral: display updates     HR unavailable = --',11,muted,False,'left');text(1535,963,'December 5, 2026 · AI-assisted diagram',10,muted,False,'right')
for ext in ('pdf','png','svg'):fig.savefig(O/f'workout_tracker_system_diagram.{ext}',dpi=180,facecolor=fig.get_facecolor())
