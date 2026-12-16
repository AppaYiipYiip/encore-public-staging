from web_lib import *
with Browser(find_browser(), size=(1280, 900)) as b:
    sign_in(b)
    print("URL:", b.js("location.href"))
    print("TEXT:", b.text()[:1200])
    print("NAV:", json.dumps(b.js("[...document.querySelectorAll('a,button,[role=tab]')].map(e=>[e.tagName,e.getAttribute('href')||'',(e.innerText||'').trim().slice(0,30)])")))
    b.shot(RAW + "admin1.png")
