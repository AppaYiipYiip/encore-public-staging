from web_lib import *
with Browser(find_browser(), size=(1280, 900)) as b:
    sign_in(b)
    b.click("button", "People"); b.pump(1.0)
    b.click("button", "Invite someone"); b.pump(1.0)
    print("TEXT:", b.text()[:900].replace("\n", " / "))
    print("FIELDS:", json.dumps(b.js("[...document.querySelectorAll('input,button,select,textarea')].map(e=>[e.tagName,e.type||'',e.id||e.name||'',(e.innerText||e.placeholder||e.value||'').slice(0,40)])")))
    b.shot(RAW + "invite1.png")
