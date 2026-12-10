import sys, json
sys.path.insert(0, "C:/Users/marwa/Desktop/better audio player/encore-live/server/encore_server")
from tests.devtools import Browser, find_browser
PW = open("C:/dev/encore-shots-rig/pw-current.txt", encoding="utf-8").read().strip()  # throwaway password, kept outside the repository (rotate_pw.py)
RAW = "C:/dev/encore-shots-rig/raw/"
with Browser(find_browser(), size=(1280, 900)) as b:
    b.go("http://localhost:4533/setup?code=K7M-4PX")
    b.pump(0.8)
    def fill(name, value):
        b.js(f"(()=>{{const e=document.getElementById('{name}');e.focus();e.value={json.dumps(value)};e.dispatchEvent(new Event('input',{{bubbles:true}}));}})()")
    fill("name", "Riley Park"); fill("user", "riley"); fill("password", PW); fill("again", PW)
    b.shot(RAW + "setup1-filled.png")
    b.js("document.querySelector('button[type=submit]').click()")
    b.pump(3.0)
    print("URL:", b.js("location.href"))
    print("TEXT:", b.text()[:1800])
    print("LINKS:", json.dumps(b.js("[...document.querySelectorAll('a,button')].map(e=>[e.tagName,e.href||'',(e.innerText||'').slice(0,40)])")))
    b.shot(RAW + "setup2-after.png")
