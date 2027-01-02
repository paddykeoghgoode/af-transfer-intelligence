import json
from collections import Counter
"""Public coverage timestamps and action summary for each successful edition."""
from html import escape
from pathlib import Path
import os
from collect import date, CLUB_DESKS


def coverage(snapshot, now):
    clubs = {club: {} for _,_,club in CLUB_DESKS if club}
    for item in snapshot['items']:
        club = item.get('club')
        stamp = date(item.get('date'))
        if not club or not stamp or club == 'Other clubs':
            continue
        row = clubs.setdefault(club,{})
        for kind in ('any',item.get('kind')):
            row[kind] = max(stamp,row.get(kind,stamp))
    def age(stamp):
        return max(0,int((now-stamp).total_seconds()/60)) if stamp else None
    def lag(minutes,limit):
        return minutes is None or minutes >= limit
    for club, row in sorted(clubs.items()):
        latest,move = age(row.get('any')),age(row.get('transfer'))
        yield ('Club',club,'No recent stories' if lag(latest,360) else 'Quiet transfers' if lag(move,720) else 'OK',latest,move)
    for s in snapshot['sources']:
        checked = age(date(s.get('last_checked')))
        latest = age(date(s.get('latest_entry')))
        status = ('Overdue' if lag(checked,60) else 'Failed '+str(s.get('http_status') or s.get('failure_detail') or s.get('error_type') or '')
                  if s.get('status')!='reachable' else 'Quiet' if lag(latest,1440) else 'OK')
        yield ('Publisher',s['title']+' · '+s['url'],status,checked,latest)


def report(snapshot,now,path=Path('clubs/freshness.html')):
    transfers = [r for r in snapshot["items"] if r.get("kind") == "transfer"]
    missing = Counter(r["language"] for r in transfers if r.get("language")
                      and r["language"] != "English" and not r.get("title_en"))
    edition = dict(updated=snapshot["updated"], transfers=len(transfers),
                   untranslated=dict(missing), retention=snapshot.get("retention"),
                   unmatched=sum(r.get("club")=="Other clubs" for r in transfers))
    path.with_name("edition.json").write_text(json.dumps(edition), encoding="utf-8")
    rows=sorted(coverage(snapshot,now),key=lambda r:(r[0],r[2]=='OK',r[2],r[1]))
    def fmt(n):
        return '—' if n is None else f'{n//60}h {n%60}m'
    def cell(value):
        return '<td>'+escape(str(value))+'</td>'
    page=['''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Attacking Football | Coverage</title>
<style>body{font:16px system-ui;color:#113c38;margin:4%}table{width:100%;border-collapse:collapse;table-layout:fixed}td,th{padding:.5em;text-align:left;overflow-wrap:anywhere;border-bottom:1px solid #ccd}th:first-child{width:42%}tr.warn{background:#fff5e0}tr.bad{background:#ffe5de}input{padding:.6em}</style>
<h1>Coverage by club and publisher</h1>''',
          '<p id="edition">GitHub edition · '+now.strftime('%d %b %Y %H:%M UTC')+'</p>',
          '<p>Ages at collection. Clubs are flagged after six hours without a story or twelve without a transfer. Publishers are overdue after an hour without a check and quiet after a day without a dated entry. Quiet periods can occur naturally.</p>',
          '<label>Find a club, publisher or status <input type="search" id="filter"></label>']
    page.append('<h2>Transfer coverage</h2><p>'+str(len(transfers))+' transfer rows · '+
                str(edition["unmatched"])+' unmatched · '+str(sum(missing.values()))+' awaiting translation</p>')
    page.append('<p>'+escape(', '.join(f'{k} {v}' for k,v in missing.most_common()))+'</p>')
    if edition['retention']:
        page.append('<p>Rows beyond cap · '+str(int(edition['retention']['dropped']))+
                    ' including '+str(int(edition['retention']['transfers_dropped']))+' transfers</p>')
    for group,headers in [('Club',['Latest story','Latest transfer']),('Publisher',['Last check','Latest entry'])]:
        page.append('<h2>'+group+'s</h2><table><tr><th>'+group+'</th><th>Status</th><th>'+'</th><th>'.join(headers)+'</th></tr>')
        for kind,name,status,a,b in rows:
            if kind!=group:continue
            style='bad' if status.startswith(('Failed','Overdue')) else 'warn' if status!='OK' else ''
            page.append('<tr class="'+style+'">'+''.join(map(cell,[name,status,fmt(a),fmt(b)]))+'</tr>')
        page.append('</table>')
    page.append('<h2>Feed yield at last check</h2><table><tr><th>Publisher</th><th>Last success (UTC)</th><th>Transfer URLs</th><th>Unique URLs</th></tr>')
    for source in snapshot['sources']:
        values = [source.get('title','')+' · '+source['url'], source.get('last_success') or '—',
                  source.get('transfer_reports','—'),source.get('unique_reports','—')]
        page.append('<tr class="yield">'+''.join(map(cell,values))+'</tr>')
    page.append('</table>')
    page.append('<script>if(Date.now()-'+str(int(now.timestamp()*1000))+'>3600000)document.querySelector("#edition").prepend("Edition overdue · ");document.querySelector("#filter").oninput=function(){for(const r of document.querySelectorAll("tr[class]"))r.hidden=!r.textContent.toLowerCase().includes(this.value.toLowerCase())}</script>')
    path.write_text('\n'.join(page),encoding='utf-8')
    problems=sum(r[2].startswith(('Failed','Overdue')) for r in rows)
    msg=f'{problems} failed or overdue feeds. {sum(r[0]=="Club" and r[2]!="OK" for r in rows)} clubs with quiet coverage.'
    print(('::warning::' if problems else '')+msg)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as out:
            out.write('\n### [Coverage by club and publisher](https://paddykeoghgoode.github.io/af-transfer-intelligence/clubs/freshness.html)\n\n'+msg+'\n')
