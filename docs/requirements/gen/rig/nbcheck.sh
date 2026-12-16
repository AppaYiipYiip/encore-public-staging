# Flags every tappable element whose centre lies in the navigation bar. NBTOP = the bar's top edge in pixels: read it with `adb shell dumpsys window windows | grep -A3 NavigationBar0` (mFrame=[0,TOP][W,H]); default 2276 (1080x2400 Android 16 emulator); 2088 on the 1080x2220 Android 10 emulator.
nbcheck() { NBTOP=${NBTOP:-2276} ui dump 2>&1 | NBTOP=${NBTOP:-2276} python -I -c "
import sys,re,os
TOP=int(os.environ.get('NBTOP','2276'))
bad=[]
for l in sys.stdin:
    m=re.match(r'\s*(\*?)\s*\(\s*(\d+),\s*(\d+)\)\s+(\d+)x(\d+)\s*(.*)',l)
    if not m: continue
    star,x,y,w,h,lab=m.groups(); x,y,w,h=map(int,(x,y,w,h))
    if star and y+h//2>TOP and h<400: bad.append(f'  UNDER THE BAR: {lab.strip()[:40]} centre y={y} height={h} bottom={y+h//2}')
print('\n'.join(bad) if bad else '  clear: no tappable element reaches below y='+str(TOP)+'')
"; }
