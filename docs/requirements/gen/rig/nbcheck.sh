# Flags every tappable element whose lower edge reaches into the 3-button bar (bar top ~ y=2276 on the 1080x2400 emulator).
nbcheck() { ui dump 2>&1 | python -I -c "
import sys,re
bad=[]
for l in sys.stdin:
    m=re.match(r'\s*(\*?)\s*\(\s*(\d+),\s*(\d+)\)\s+(\d+)x(\d+)\s*(.*)',l)
    if not m: continue
    star,x,y,w,h,lab=m.groups(); x,y,w,h=map(int,(x,y,w,h))
    if star and y+h//2>2276 and h<400: bad.append(f'  UNDER THE BAR: {lab.strip()[:40]} centre y={y} height={h} bottom={y+h//2}')
print('\n'.join(bad) if bad else '  clear: no tappable element reaches below y=2276')
"; }
