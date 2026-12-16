"""The Jam link page a browser shows (W-11, /encore/jam/<code>): python web_jam.py CODE   (a live Jam's code, from the phone's Jam screen)

Takes two pictures into the rig's raw folder: the page for the live code and the page for a link that is not a whole link. Nothing is typed; the page is
public. Run from this folder without -I (the helper module sits beside it).
"""
from web_lib import *

code = sys.argv[1]
with Browser(find_browser(), size=(900, 1000)) as b:
    for name, path in (("W-11--web-jam-link-page", f"/encore/jam/{code}"), ("W-11--web-jam-link-page-not-whole", f"/encore/jam/{code[:5]}")):
        b.go(BASE + path)
        b.pump(1.5)
        b.shot(RAW + name + ".png")
        print(name, "|", b.text()[:240].replace("\n", " / "))
