from urllib.parse import parse_qsl, urlencode, urlsplit


def article_key(url):
    if not isinstance(url, str):
        return ""
    try:
        u = urlsplit(url)
        if u.scheme != "https" or not u.hostname or u.username is not None or u.port not in (443, None):
            return ""
        host = u.hostname.lower().removeprefix("www.")
        query = urlencode(sorted(
            ((k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in ("fbclid", "gclid", "msclkid", "mc_cid", "mc_eid", "dclid", "igshid", "srsltid", "wbraid", "gbraid")),
            key=lambda p: p[0],
        ))
        return host + u.path.rstrip("/") + ("?" + query if query else "")
    except (ValueError, TypeError):
        return ""
