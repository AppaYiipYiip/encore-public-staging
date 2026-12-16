from web_lib import *
import re
with Browser(find_browser(), size=(1280, 900)) as b:
    sign_in(b)
    b.click("button", "People"); b.pump(1.0)
    b.click("button", "Invite someone"); b.pump(0.8)
    b.shot(RAW + "W-03--web-admin-invite-dialog.png")
    fill(b, "invite-for", "Sara")
    b.click("button", "Make the invitation"); b.pump(1.5)
    t = b.text()
    print("TEXT:", t[-700:].replace("\n", " / "))
    m = re.search(r"(http\S*/encore/join/[A-Za-z0-9_-]+|/encore/join/[A-Za-z0-9_-]+)", t + " " + str(b.js("[...document.querySelectorAll('input,a')].map(e=>e.value||e.href||'').join(' ')")))
    print("LINK:", m.group(1) if m else None)
    b.shot(RAW + "W-03--web-admin-invite-made.png")
    open(RAW + "invite-link.txt", "w").write(m.group(1) if m else "")
