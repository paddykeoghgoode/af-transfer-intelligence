import json, os, urllib.request, hashlib, time
from collections import Counter
from pathlib import Path
from discover import LANG
def main():
    path=Path("data.json")
    data=json.loads(path.read_text())
    cachepath=Path("translation-cache.json")
    cache=json.loads(cachepath.read_text()) if cachepath.exists() else {}
    endpoint=os.environ.get("AF_TRANSLATE_URL","").rstrip("/")
    codes={v:k for k,v in LANG.items()}
    attempts=0
    deadline=time.monotonic()+210
    engines={}
    if not endpoint:
        try:
            import argostranslate.package as pkg
            import argostranslate.translate as tr
            counts=Counter(codes.get(x.get("language")) for x in data["items"] if not x.get("title_en"))
            installed={p.from_code for p in pkg.get_installed_packages() if p.to_code=="en"}
            missing=[c for c,n in counts.most_common() if c and c!="en" and c not in installed][:2]
            if missing:
                pkg.update_package_index()
                available=pkg.get_available_packages()
                for c in missing:
                    p=next((p for p in available if p.from_code==c and p.to_code=="en"),None)
                    if p:
                        try: pkg.install_from_path(p.download())
                        except Exception as e: print("Model unavailable",c,type(e).__name__)
            langs=tr.get_installed_languages()
            target=next((l for l in langs if l.code=="en"),None)
            if target:
                for l in langs:
                    if l.code!="en":
                        try: engines[l.code]=l.get_translation(target)
                        except Exception: pass
        except Exception as e: print("Offline translation unavailable",type(e).__name__)
    for row in data["items"]:
        lang=codes.get(row.get("language"))
        if not lang or lang=="en": continue
        key=hashlib.sha256((lang+"|"+row["title"]).encode()).hexdigest()
        if row.get("title_en"): cache[key]=row["title_en"]
        if key not in cache and endpoint.startswith("https://") and attempts<100:
            attempts+=1
            try:
                payload={"q":row["title"],"source":lang,"target":"en","format":"text"}
                if os.environ.get("AF_TRANSLATE_KEY"): payload["api_key"]=os.environ["AF_TRANSLATE_KEY"]
                req=urllib.request.Request(endpoint+"/translate",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
                with urllib.request.urlopen(req,timeout=5) as r: result=json.loads(r.read(100000)).get("translatedText")
                if isinstance(result,str) and result.strip(): cache[key]=result
            except Exception:
                print("Translation unavailable; retaining original")
                break
        if key not in cache and lang in engines and attempts<300 and time.monotonic()<deadline:
            attempts+=1
            try:
                result=engines[lang].translate(row["title"])
                if result and result.strip(): cache[key]=result
            except Exception: pass
        if key in cache: row["title_en"]=cache[key]
    cachepath.write_text(json.dumps(dict(list(cache.items())[-15000:]),ensure_ascii=False))
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2))
    print("Cached translations:",len(cache),"service configured:",bool(endpoint))
if __name__=="__main__": main()
