"""Screenshots of parts of the requirement pages, to look at them (diagrams, drawings): python page_shots.py OUT_DIR page.html#anchor [...]

Each argument makes one picture of the viewport after scrolling to the anchor. Only for checking the pages by eye; nothing is committed from it.
"""
import os
import sys

sys.path.insert(0, "C:/Users/marwa/Desktop/better audio player/encore-live/server/encore_server")
from tests.devtools import Browser, find_browser  # noqa: E402

REQ = "C:/Users/marwa/Desktop/better audio player/encore-live/docs/requirements/"
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
with Browser(find_browser(), size=(1280, 1000)) as b:
    for n, arg in enumerate(sys.argv[2:], 1):
        page, _, anchor = arg.partition("#")
        b.go("file:///" + REQ + page)
        b.pump(1.0)
        if anchor.startswith("h:"):
            want, _, off = anchor[2:].partition("@")
            b.js("(function(){var h=Array.from(document.querySelectorAll('h2,h3')).find(function(h){return h.textContent.includes(%r)});if(h){window.scrollTo({top:h.getBoundingClientRect().top+window.scrollY+%d,behavior:'instant'})}})()" % (want, int(off or 0)))
            anchor = want.replace(" ", "-")[:20]
        elif anchor:
            b.js(f"(document.getElementById({anchor!r})||document.body).scrollIntoView()")
        b.pump(1.0)
        path = f"{out}/{n:02d}-{page.replace('.html', '')}-{anchor or 'top'}.png"
        b.shot(path)
        print(path)
