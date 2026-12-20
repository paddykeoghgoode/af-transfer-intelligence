import json, os, urllib.request, hashlib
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
        if key in cache: row["title_en"]=cache[key]
    cachepath.write_text(json.dumps(dict(list(cache.items())[-15000:]),ensure_ascii=False))
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2))
    print("Cached translations:",len(cache),"service configured:",bool(endpoint))
if __name__=="__main__": main()
