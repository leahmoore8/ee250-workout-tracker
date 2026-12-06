import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch
from pathlib import Path
O=Path(__file__).resolve().parent
C={'blue':'#295494','purple':'#6d56a0','coral':'#ff7651','rose':'#f25d71','pink':'#d2528d','plum':'#a4529d','ink':'#303344','muted':'#626477','line':'#ddd7e4'}
plt.rcParams['svg.fonttype']='none'
fig,ax=plt.subplots(figsize=(20,14));fig.subplots_adjust(0,0,1,1);fig.patch.set_facecolor('#fcfafc');ax.set(xlim=(0,1800),ylim=(1260,0));ax.axis('off')
def txt(x,y,s,size=14,color='ink',weight='normal',ha='left'):
 ax.text(x,y,s,fontsize=size,color=C.get(color,color),weight=weight,ha=ha,va='top',linespacing=1.5,fontfamily='DejaVu Sans')
def box(x,y,w,h,title,body,color='blue',size=13):
 ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size=12',facecolor='white',edgecolor=C['line'],linewidth=1.2))
 ax.plot([x+16,x+w-16],[y,y],color=C[color],lw=4,solid_capstyle='round')
 txt(x+18,y+20,title,17,color,'bold');txt(x+18,y+65,body,size)
def arrow(points,color='blue',dashed=False):
 for a,b in zip(points[:-2],points[1:-1]):ax.plot([a[0],b[0]],[a[1],b[1]],color=C[color],lw=2,ls='--' if dashed else '-')
 ax.add_patch(FancyArrowPatch(points[-2],points[-1],arrowstyle='-|>',mutation_scale=14,color=C[color],lw=2,linestyle='--' if dashed else '-'))
txt(55,35,'EE 250  /  SYSTEM ARCHITECTURE',13,'purple','bold')
txt(55,72,'Wrist-worn smart workout tracker',31,'ink','bold')
txt(55,127,'The wearable measures motion and light. The laptop interprets the workout and sends display updates back.',16,'muted')
ax.add_patch(FancyBboxPatch((40,195),605,790,boxstyle='round,pad=0,rounding_size=16',facecolor='#f0edf6',edgecolor='none'))
ax.add_patch(FancyBboxPatch((675,195),1085,790,boxstyle='round,pad=0,rounding_size=16',facecolor='#edf2f8',edgecolor='none'))
txt(60,215,'01  WEARABLE',16,'purple','bold');txt(695,215,'02  LAPTOP  /  LOCAL SERVICES',16,'blue','bold')
txt(60,250,'ESP32-S3 DevKitC-1 + soldered harness\ninside a custom 3D-printed enclosure',13,'muted')
txt(695,250,'USB connection; Python in .venv; Mosquitto broker; browser dashboard. No cloud service required.',13,'muted')
box(60,335,245,145,'MPU6050  /  0x68','Acceleration + rotation\n6 axes, about 50 Hz','purple')
box(60,515,245,145,'MAX30102  /  0x57','Red + infrared PPG\n50 Hz FIFO acquisition\nRaw PPG, not BPM','pink')
box(370,335,255,325,'ESP32 firmware','Reads both sensors\nChecks identity / faults\n\nOne shared I2C bus;\none task owns access\n\nStreams tagged PPG +\nexisting IMU CSV rows','purple')
box(700,335,270,325,'USB / Python bridge','Owns the serial port\nChecks gaps and resets\n\nPPG + concurrent IMU:\n12 s trailing window,\nfilter + peak detection,\nmotion / quality checks\n\nCandidate BPM or --','coral',12.5)
box(1040,335,250,325,'Mosquitto / MQTT','Local message broker\nQoS 1; no retained data\n\nForward topic:\nworkout/imu/v1\n\nRaw motion + optional\nexperimental HR status','blue',12.5)
box(1360,335,375,325,'Python + web dashboard','Workout tracker on laptop:\nbias / axis correction -> reps\n-> sets -> elapsed rest\n\nBrowser polls local HTTP API:\nreps, sets, rest, movement plot,\nHR candidate + quality status\n\nhttp://127.0.0.1:8000','plum',12.5)
# Sensor shared bus branches, below left boundaries.
ax.plot([330,330],[400,920],color=C['purple'],lw=2)
for y in (410,590):arrow([(305,y),(330,y),(330,490),(370,490)],'purple')
# Acquisition forward path
arrow([(625,470),(700,470)]);txt(662,420,'USB',11,'blue','bold','center')
arrow([(970,470),(1040,470)]);txt(1005,420,'publish',10,'blue',ha='center')
arrow([(1290,470),(1360,470)]);txt(1325,420,'subscribe',10,'blue',ha='center')
# Return command path, presented as linked broker/bridge stages.
for x in (1540,1165,835,500):ax.plot([x,x],[660,735],color=C['coral'],lw=2)
arrow([(1540,735),(1165,735)],'coral');arrow([(1165,735),(835,735)],'coral');arrow([(835,735),(500,735),(500,660)],'coral')
for x in (1165,835):ax.plot(x,735,'o',color=C['coral'],ms=5)
txt(1325,695,'workout/display/v1',12,'coral',ha='center')
txt(665,695,'USB: DISPLAY1',12,'coral',ha='center')
txt(1025,766,'RETURN PATH  /  Host-calculated set, reps, state and rest; no rep counting on ESP32',12,'coral','bold',ha='center')
box(60,835,245,130,'OLED  /  0x3C','Workout metrics + status\nHR remains -- for now','plum')
arrow([(330,920),(305,920)],'purple')
txt(370,825,'SHARED WIRING',12,'purple','bold');txt(370,857,'SDA GPIO 8 / SCL GPIO 9\n3.3 V + common GND\nOLED updates below IMU rate',12,'muted')
box(700,825,1035,140,'Recording and replay  /  separate workflows','Capture tools save real PPG + IMU CSV files for plots and offline analysis. They use the serial port separately.\nSynthetic fixtures and recorded IMU replay exercise laptop processing without the wearable connected.', 'blue',13)
# Footer panels
box(55,1015,535,175,'Faults and stale readings','Sensor faults stop/disable affected acquisition; gaps are not rest.\nDashboard flags interrupted data and clears HR. OLED requests\nHOST OFFLINE after 5 s without commands, or SENSOR FAULT.\nA failed shared bus can prevent the screen itself from updating.','rose',11.5)
box(630,1015,535,175,'What has been demonstrated','Real IMU capture; 10 reps in one 10-curl calibration;\nrecorded-data MQTT replay; physical static OLED text.\nLive laptop pipeline, HR suppression and return commands\npassed synthetic / emulated-serial tests; firmware builds.','blue',11.5)
box(1205,1015,535,175,'What still needs hardware validation','Repeated IMU communication errors remain unresolved.\nNew firmware + physical USB/OLED return path need testing.\nReal PPG contact quality and BPM accuracy are unvalidated.\nNo SpO2 or next-set readiness recommendation is implemented.','pink',11.5)
txt(55,1220,'Blue = forward data   |   Coral = display commands   |   Purple = shared I2C bus',11,'muted')
txt(1740,1220,'Implementation snapshot: December 5, 2026  |  AI-assisted diagram',10,'muted',ha='right')
for ext in ('pdf','svg','png'):fig.savefig(O/f'workout_tracker_system_diagram_detailed.{ext}',dpi=180,facecolor=fig.get_facecolor())
