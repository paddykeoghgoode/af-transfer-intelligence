# January transfer feed audit

28 December 2026 · P0-04 · AF-02.02/04/06/10 · [PR #86](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/86)

## Collection evidence

| UTC | Endpoints | Recent | Stale | Undated | Failed |
| --- | ---: | ---: | ---: | ---: | ---: |
| [09:31:49](https://github.com/paddykeoghgoode/af-transfer-intelligence/blob/33ade6bf646eec20fb6c5aae2f988c5c79699aad/data.json) | 767 | 658 | 59 | 5 | 45 |
| [09:40:39](https://github.com/paddykeoghgoode/af-transfer-intelligence/blob/d49fcf512cf789181dbbf20cd54e2db643720c4f/data.json) | 770 | 661 | 59 | 5 | 45 |

Three discovered feeds joined from stadionews.it, nation.cymru and mancitynews.com. None left. The same 45 URLs failed twice. Only the second snapshot provides HTTP codes. A recent feed can have no relevant articles.

## Replacement decisions

[First targeted check](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/runs/52286371605) and [second targeted check](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/runs/52286822959) fetched the alternatives without publishing. Seven repeated failures had a 404 or 410 in the second collection and a recent same-publisher alternative in both targeted checks. Keep these alternatives in configuration even if discovery rotates. Preserve the existing clocks for the replacement URLs. They were already counted as reachable. Sections may differ.

| Retired URL | Pinned alternative |
| --- | --- |
| https://www.foot-national.com/rss | https://www.foot-national.com/rss/ligue-1.html |
| https://www.estadiodeportivo.com/rss/ | https://www.estadiodeportivo.com/sitemaps/rss.xml |
| https://www.ajaxshowtime.com/rss | https://www.ajaxshowtime.com/sitemap/news.xml |
| https://www.fr12.nl/rss | https://www.fr12.nl/sitemap/news.xml |
| https://www.gazzetta.gr/rss.xml | https://gazzetta.gr/football/rss |
| https://westhamworld.co.uk/feed | https://westhamworld.co.uk/sitemap/news.xml |
| https://cityxtra.co.uk/feed/ | https://cityxtra.co.uk/rss/CITYXTRA/full |

Replaying the list gives 763 endpoints and 38 previously failed URLs remaining. This is a configuration comparison. No recovery of a dead URL is claimed. Ghana Soccernet, Football Today, Bulinews and AreaNapoli have other reachable sections but the failing routes remain under observation. Fichajes failed XML validation on the second alternative check. Keep its England route under review and preserve the XML limits.

## Remaining checks

Transfer Intelligence maintainers own these exceptions. On the next full RSS collection, compare each endpoint with its own status, last success and failure streak. Use only separately verified reporting or retained recent articles. Show gaps when no evidence exists. Recheck stale and undated sources at the next collection without assigning new publication dates. Review unsupported routes with the publisher before retiring them. Respect access denials and retry delays.

### 403 · 13

Keep access controls intact. Use permitted alternative publishers.

- https://www.les-transferts.com/feed
- https://www.ua-football.com/rss/all.xml
- https://www.zerozero.pt/rss.php
- https://www.ojogo.pt/rss/
- https://www.sport.es/es/rss/futbol/rss.xml
- https://www.eldesmarque.com/feed/
- https://www.futbolred.com/rss
- https://www.encancha.cl/rss/
- https://www.reviersport.de/rss/
- https://www.manutd.com/en/rss
- https://hammyend.com/index.php/feed
- https://www.spurscommunity.co.uk/feed/
- https://futebolbaiano.com.br/feed

### 404 · 11

Check publisher-advertised replacement sections.

- https://www.calciomercato.com/rss
- https://www.foot01.com/rss
- https://www.tycsports.com/rss.xml
- https://www.ligainsider.de/rss/
- https://www.fussball.news/feed/
- https://www.meczyki.pl/rss
- https://www.efotbal.cz/rss
- https://www.twtd.co.uk/rss
- https://www.dailypost.co.uk/all-about/wrexham-fc?service=rss
- https://portugoal.net/?format=feed&type=rss
- https://www.fichajes.net/rss/inglaterra

### 500 · 3

Allow the existing bounded retry unless the publisher specifies a delay.

- https://www.ghanasoccernet.com/feed
- https://footballghana.com/feed
- https://www.kingfut.com/feed/

### ParseError · 5

Review XML format and truncation with the publisher.

- https://ge.globo.com/rss/ge/futebol/
- https://www.espn.com/espn/rss/soccer/news
- https://scotwomensfootball.com/feed
- https://www.areanapoli.it/rss/rss.xml
- https://lutontown.co.uk/rss.xml

### ValueError · 5

Inspect size, document type and root element diagnostics on the next run.

- https://www.fanatik.com.tr/rss
- https://www.footballtoday.com/feed/
- https://www.unitedrant.co.uk/feed/
- https://www.bournemouthecho.co.uk/sport/cherries/rss/
- https://bulinews.com/rss

### URLError · 1

Recheck connectivity on the next cycle.

- https://rss.maxifoot.com/football-transfert.xml

## Reader and January checks

- The saved list contained 3,500 transfers. A Welsh general-news tag promoted 49 rows that failed the new football context check. Recheck legitimate Welsh coverage and other multilingual feeds after publication.
- Coventry had zero retained reports in the saved sample. The second targeted check traced two Coventry Telegraph links through retention and Club Hub generation in memory. Counts can change as the three-day interval moves. Verify the served Hub separately.
- Earliest detected publication is the earliest dated article available in the group. It does not prove who broke the story. Matching syndicated copies remain linked without increasing the Hub's corroboration count.
- The ledger validator accepted 61 reviewed moves, with no January 2027 entries. Require an official announcement and manual review before adding a completed deal. Do not infer named arrivals from rumours. Continue checking Coventry, Hull, Ipswich, Brentford and Fulham.
- After merge, check two full collections, the live club reports, Today and direction filters, pagination, sorting and midnight rollover. The controlled outage and recovery tests are separate from live results. Revert the PR to restore previous routing and ranking. No snapshot migration is required.
