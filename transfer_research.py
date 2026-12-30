"""Private observations become aggregate evidence only after documented review."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
import json
import re
from transfer_ledger import likelihood


def host(url):
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def scorecards(observations, reviews, now):
    """60-day completion frequency. Pending and disputed outcomes are never losses."""
    groups=defaultdict(list)
    pending=Counter()
    for key, row in observations.items():
        domain=host(row["source"])
        author=row.get("byline","")
        keys=["all","host:"+domain]
        if author:
            keys.append("writer:"+domain+"|"+author)
        review=reviews.get(key)
        if not review:
            pending.update(keys)
            continue
        observed=datetime.fromisoformat(row["observed"])
        settled=datetime.fromisoformat(review["reviewed_at"])
        if (type(review.get("completed")) is not bool or not review.get("reviewer")
                or not re.fullmatch(r"https://[^/\s]+/[^\s]+",review.get("evidence",""))
                or not observed+timedelta(days=60)<=settled<=now):
            raise ValueError("Invalid 60-day outcome review")
        for group in keys:
            groups[group].append(dict(deal=key,band="observed",observed=observed.date().isoformat(),
                                      settled=settled.date().isoformat(),completed=review["completed"]))
    output={}
    for group in set(groups)|set(pending)|{"all"}:
        rows=groups[group]
        stats=likelihood(rows,now.date(),"observed")
        stats["pending"]=pending[group]+len(rows)-stats["n"]
        # Withhold estimates if any past-due cases lack review. Avoid selection bias.
        output[group]=stats
    if any(datetime.fromisoformat(r["observed"])+timedelta(days=60)<now and k not in reviews
           for k,r in observations.items()):
        for stats in output.values():
            stats.update(percent=None,interval95=None,status="review_overdue")
    return output


def calibrated_links(observations, reviews, now):
    """Calibrate first-publisher estimates on later, disjoint reviewed moves.

    Each estimate uses only reviews available before the observation. Group raw
    rates in fixed 20-point bands, then use the observed completion rate of
    earlier out-of-time forecasts in that band. No future cases in either step.
    """
    import heapq
    pending=[]
    domains=defaultdict(Counter)
    buckets=defaultdict(list)
    forecasts={}
    for key,row in sorted(observations.items(),key=lambda item:(datetime.fromisoformat(item[1]["observed"]),item[0])):
        at=datetime.fromisoformat(row["observed"])
        if at>now:
            continue
        while pending and pending[0][0]<at:
            _,old,domain,band=heapq.heappop(pending)
            result=reviews[old]["completed"]
            domains[domain][result]+=1
            if band is not None:
                buckets[band].append(dict(deal=old,band=band,completed=result,
                    observed=observations[old]["observed"][:10],settled=reviews[old]["reviewed_at"][:10]))
        domain=host(row["source"])
        counts=domains[domain]
        n=sum(counts.values())
        band=min(4,(5*counts[True])//n) if n>=30 else None
        if key in reviews:
            heapq.heappush(pending,(datetime.fromisoformat(reviews[key]["reviewed_at"]),key,domain,band))
        elif band is not None and at<=now<at+timedelta(days=60):
            report=likelihood(buckets[band],at.date(),band)
            if report["percent"] is not None:
                forecasts[key]=dict(report,as_of=row["observed"],source_n=n,expires=row["review_after"])
    return forecasts


def depth(registry, now, club_key):
    counts=defaultdict(Counter)
    for record in registry.values():
        if record.get("identity_status") in ("quarantined","ambiguous"):
            continue
        claims=record.get("wiki_memberships") or {}
        if len(claims)!=1:
            continue
        club,claim=next(iter(claims.items()))
        try:
            age=now-datetime.fromisoformat(claim["observed_at"].replace("Z","+00:00"))
        except (ValueError,TypeError,KeyError,AttributeError):
            continue
        pos=claim.get("position")
        if pos in ("GK","DF","MF","FW") and timedelta(0)<=age<=timedelta(days=7):
            counts[club_key(club)][pos]+=1
    return counts


def attach(feeds, registry, observations, reviews, now, club_key, profile_ids):
    stats=scorecards(observations,reviews,now)
    forecasts={} if stats['all']['status']=='review_overdue' else calibrated_links(observations,reviews,now)
    squads=depth(registry,now,club_key)
    for club,feed in feeds.items():
        counts=squads.get(club,{})
        rows=feed["items"]
        candidates=defaultdict(dict)
        for row in rows:
            pid=row.get("player_id","")
            if pid and row.get("direction")=="arrival" and row.get("from_club"):
                key=pid+"|"+club_key(row["from_club"])+"|"+club
                if key in forecasts and observations[key]["source"]==urlsplit(row["url"])._replace(query="",fragment="").geturl():
                    row["transfer_forecast"]=forecasts[key]
            if pid in profile_ids:
                row["archive_profile"]=pid
            if (pid and row.get("direction")=="arrival" and row.get("player_name")
                    and row.get("player_position") in ("GK","DF","MF","FW")):
                candidates[row["player_position"]][pid]=row["player_name"]
        panel={"baseline":stats["all"],"sources":{},"writers":{}}
        if 18<=sum(counts.values())<=45 and len(counts)==4:
            panel["depth"]=dict(counts)
            panel["links"]={p:list(dict.fromkeys(names.values()))[:4] for p,names in candidates.items()}
        for row in rows:
            domain=host(row["url"])
            author=str(row.get("author") or "").strip().casefold()
            for group,key,field in [("host:",domain,"sources"),("writer:",domain+"|"+author,"writers")]:
                if group+key in stats:
                    panel[field][key]=stats[group+key]
        if len(json.dumps(feed,ensure_ascii=False).encode())+len(json.dumps(panel).encode())<1990000:
            feed["research"]=panel
