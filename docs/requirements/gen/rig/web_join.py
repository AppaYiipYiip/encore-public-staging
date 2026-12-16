from web_lib import *
code = open(RAW + "invite-link.txt").read().rsplit("/", 1)[1]
with Browser(find_browser(), size=(430, 900)) as b:   # a phone-width browser: W-05 is a page for a person on a phone
    b.go(f"{BASE}/encore/join/{code}"); b.pump(1.0)
    print("TEXT:", b.text()[:700].replace("\n", " / "))
    b.shot(RAW + "W-05--web-join-page-valid.png")
    b.go(f"{BASE}/encore/join/AAAA-BBBB-CCCC"); b.pump(1.0)
    print("DEAD:", b.text()[:400].replace("\n", " / "))
    b.shot(RAW + "W-05--web-join-page-dead-link.png")
