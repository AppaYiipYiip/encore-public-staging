import sys, json
sys.path.insert(0, "C:/Users/marwa/Desktop/better audio player/encore-live/server/encore_server")
from tests.devtools import Browser, find_browser
url = sys.argv[1]
out = sys.argv[2]
with Browser(find_browser(), size=(1280, 900)) as b:
    b.go(url)
    b.pump(1.0)
    print("URL:", b.js("location.href"))
    print("TEXT:", b.text()[:1500])
    print("INPUTS:", json.dumps(b.js("[...document.querySelectorAll('input,button,select,a')].map(e=>[e.tagName,e.type||'',e.name||e.id||'',(e.innerText||e.placeholder||'').slice(0,40)])")))
    b.shot(out)
