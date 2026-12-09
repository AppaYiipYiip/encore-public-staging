from web_lib import *
PAGES = [("Home", "W-02--web-admin-home"), ("People", "W-03--web-admin-people"), ("Away from home", "W-04--web-admin-away-from-home"), ("Backups", "W-04--web-admin-backups")]
with Browser(find_browser(), size=(1280, 1000)) as b:
    sign_in(b)
    for label, name in PAGES:
        b.click("button", label)
        b.pump(1.5)
        b.shot(RAW + name + ".png")
        print(name, "|", b.text()[:160].replace("\n", " / "))
