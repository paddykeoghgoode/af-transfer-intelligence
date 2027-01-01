import json, os, urllib.request, hashlib, time
from collections import Counter
from pathlib import Path
from discover import LANG

CODES = {v:k for k,v in LANG.items()}


def cache_key(lang, title):
    return hashlib.sha256((lang+"|"+title).encode()).hexdigest()


def usable(text, original):
    return (isinstance(text, str) and bool(text.strip()) and len(text.encode()) <= 2048
            and " ".join(text.casefold().split()) != " ".join(original.casefold().split()))


def archive_translation(row, cache):
    """Apply late translations to archived rows without changing the source headline."""
    lang = CODES.get(row.get("language"))
    if not lang or lang == "en":
        return
    title = row["title"]
    if (lang == "de" and title == "Bayer wehrt Transfer-Angriff ab"
            and row.get("url") == "https://www.fussballtransfers.com/a4900179400118322452-bayer-wehrt-transfer-angriff-ab"):
        row.update(title_en="Bayer Leverkusen fend off a transfer approach", translation_source="reviewed")
        return
    text = cache.get(cache_key(lang, title))
    if usable(text, title):
        row["title_en"] = text.strip()
    elif not usable(row.get("title_en"), title):
        row.pop("title_en", None)


def main(apply_only=False, cache_only=False):
    path=Path("data.json")
    data=json.loads(path.read_text())
    cachepath=Path("translation-cache.json")
    cache=json.loads(cachepath.read_text()) if cachepath.exists() else {}
    endpoint=os.environ.get("AF_TRANSLATE_URL","").rstrip("/")
    codes=CODES
    attempts=0
    deadline=time.monotonic()+210
    engines={}
    if not endpoint and not apply_only:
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
    # Spend the limited translation budget on transfer reports before other news.
    for row in sorted(data["items"], key=lambda r:r.get("kind")!="transfer"):
        lang=codes.get(row.get("language"))
        if not lang or lang=="en": continue
        key=cache_key(lang, row["title"])
        if not usable(cache.get(key), row["title"]):
            cache.pop(key, None)
        if usable(row.get("title_en"), row["title"]):
            cache.setdefault(key, row["title_en"])
        else:
            row.pop("title_en", None)
        if apply_only:
            if key in cache: row["title_en"]=cache[key]
            continue
        if key not in cache and time.monotonic()<deadline and endpoint.startswith("https://") and attempts<100:
            attempts+=1
            try:
                payload={"q":row["title"],"source":lang,"target":"en","format":"text"}
                if os.environ.get("AF_TRANSLATE_KEY"): payload["api_key"]=os.environ["AF_TRANSLATE_KEY"]
                req=urllib.request.Request(endpoint+"/translate",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
                with urllib.request.urlopen(req,timeout=5) as r: result=json.loads(r.read(100000)).get("translatedText")
                if usable(result,row["title"]): cache[key]=result.strip()
            except Exception:
                print("Translation unavailable; retaining original")
                endpoint=""
        if key not in cache and lang in engines and attempts<300 and time.monotonic()<deadline:
            attempts+=1
            try:
                result=engines[lang].translate(row["title"])
                if usable(result,row["title"]): cache[key]=result.strip()
            except Exception: pass
        if key in cache: row["title_en"]=cache[key]
    if not apply_only: cachepath.write_text(json.dumps(dict(list(cache.items())[-15000:]),ensure_ascii=False))
    if not cache_only: path.write_text(json.dumps(data,ensure_ascii=False,indent=2))
    print("Cached translations:",len(cache),"service configured:",bool(endpoint))
    print("Remaining by language:",dict(Counter(r.get("language") for r in data["items"]
          if r.get("language")!="English" and not r.get("title_en"))))
if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--apply-only",action="store_true")
    modes.add_argument("--cache-only",action="store_true")
    main(**vars(parser.parse_args()))
