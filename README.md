# AF | Transfer Intelligence
## January priorities · 2 January 2027

This is the current checklist. Checked implementation items refer to main. Production checks require separate evidence. The December sections below preserve test procedures and historical baselines. PRs #2 and #54 are closed.

### 1. Collection frequency

- [x] Add incremental polling, official club rotation and 30-day D1 storage ([#108](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/108)), expand Worker coverage to 63 feeds ([#109](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/109)) and add freshness monitoring ([#110](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/110)).
- [ ] Verify the deployed Worker version, cron, D1 writes and consumer cursor. Compare source arrival, Worker ingestion, Actions start, snapshot publication and WordPress visibility in UTC. Target 5–10 minutes for new reports. On 1 January refresh commits were 140 minutes apart at 18:12 and 20:32 UTC. Commit gaps alone cannot establish Worker downtime.
- [ ] Verify [watchdog dispatch](ops/README.md), GitHub fallback, concurrent writes, retries and alert delivery after 30 minutes of stale data.

- [x] Configure the separate watchdog in `ops/` to check every five minutes and dispatch at five minutes of snapshot age. The linked one-minute D1 Worker uses the root configuration and does not publish to GitHub Pages. Deploy the watchdog separately and verify both paths.
- [x] Test fresh, stale, unavailable and invalid publication markers locally. The small [edition marker](https://paddykeoghgoode.github.io/af-transfer-intelligence/clubs/edition.json) falls back to the full snapshot on older deployments.

### 2. Documentation

- [x] Separate merged changes from production checks and consolidate January priorities here.
- [ ] Record deployed revisions and dated results for each production check.

### 3. Coverage audit

- [x] Prioritise transfer translations and apply late translations to profiles ([#112](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/112)). Translation cache commits appeared on 1 January at 18:09 and 23:33 UTC.
- [x] Add portrait diagnostics and extend verified Commons checks ([#111](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/111), [#113](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/113)).
- [ ] Compare successive snapshots for missing translations by language, queue age, oldest report, 72-hour coverage, overflow, unmatched clubs and duplicates. Verify 30-day D1 retention separately.
- [ ] Publish per-feed last success, errors, transfer yield and duplicate share. Separate inactive feeds from broken endpoints.

- [x] Compare two [1 January](https://github.com/paddykeoghgoode/af-transfer-intelligence/commit/dc5b7000e16dac46f8ca1b571cd79abf31e7390b) [editions](https://github.com/paddykeoghgoode/af-transfer-intelligence/commit/2928249909eb30fd79157151d1040178d07fab59). Counts below use transfer rows, including separate club associations.

| UTC | Transfer rows | Distinct URLs | Missing English / foreign | Other clubs | Failed feeds | Reachable with zero transfers |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 22:46 | 6,016 | 5,058 | 3,142 / 3,883 | 2,005 | 32 | 228 |
| 23:34 | 6,049 | 5,081 | 2,818 / 3,906 | 2,018 | 31 | 230 |

Italian accounted for 1,326 missing translations in the later edition, French 350 and Portuguese 311. The oldest transfer was 71 hours 42 minutes old. The edition hit 10,000 rows. Earlier snapshots lack drop counters, so the time span alone cannot prove complete retention. Check the [coverage dashboard](https://paddykeoghgoode.github.io/af-transfer-intelligence/clubs/freshness.html) for future counts. Distinct URLs can cover several clubs and do not measure syndication.

- [x] Verify cap counters in the [2 January 01:43 UTC snapshot](https://github.com/paddykeoghgoode/af-transfer-intelligence/commit/620777169a4276ecf4025557d00b0c15abd4e125). Of 11,467 eligible rows, 1,467 general news rows and zero transfer rows were dropped. The oldest transfer was 71 hours 43 minutes old. Of 5,753 transfer rows, 1,617 lacked a club and 2,701 of 3,645 foreign-language rows lacked English titles. This is one edition. Repeat at peak load.
- [x] Verify the full club build locally against that snapshot. The [publication fix](https://github.com/paddykeoghgoode/af-transfer-intelligence/commit/fb6d18939c4b5b93ffff70e8a2f4a8ec4acb0df4) writes the marker after cleanup and excludes archive rows from live counts.
- [x] Verify the [publication run](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/runs/53231625890) on GitHub Pages. At 01:48 UTC the marker, dashboard and data.json agreed on 5,756 live transfer rows. No transfers were dropped by the cap. FootMarseille recovered. The previous edition was 5 minutes 11 seconds earlier. Both editions followed repository changes, so scheduled delivery is still unproven.
- [ ] Investigate the remaining 31 failed sources. Check translation throughput for Italian first (1,391 missing titles).

### 4. Feed expansion

- [x] Reconcile [#103](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/103) with current feeds and validate deduplication and club context before merging.
- [x] Verify all 12 regional endpoints appeared in the 01:43 UTC collection. Eleven responded and eight returned transfer matches. FootMarseille returned a URL error.
- [ ] Prioritise English local and Championship coverage, then regional sources in Italy, Spain, Germany, France, Portugal, the Netherlands and Turkey. Test Brazilian and Argentine outlets and official club announcements against coverage gaps.

### 5. Identification and story quality

- [x] Add Italian and Japanese club aliases, filter multilingual transfer vocabulary from name candidates, normalise additional tracking URLs and require transfer evidence on three mixed-news publishers. Replay on the later snapshot flags 409 rows from these publishers for exclusion. Review future samples for false positives.

- [ ] Improve multilingual player and club matching, preserve ambiguous cases and check loan versus parent club.
- [ ] Group syndicated stories and repeated quotes while retaining original sources and independent reports. Test rejected bids, negotiations, medicals, agreements and confirmed moves.

### WordPress and follow-up features

- [ ] Verify profile canonicals, redirects, invalid IDs and sitemap entries using the December checks.
- [ ] Review compact profiles, verified portraits and crests, ranked destinations, latest changes above timelines, grouped cards, mobile filters and removal of empty metrics. Use 100+ for capped club counts.
- [ ] Verify incoming, outgoing and confirmed club views, a confirmed transfers directory, watchlists, changes since last visit and opt-in alerts.
- [ ] Track momentum across independent publishers, daily changes, original sources and complete transfer histories. Measure journalist accuracy only after recording outcomes. Add squad needs and FPL implications.

## Player directory and profile experience · 31 December 2026

The public transfer-rumour player directory lives at [Attacking Football](https://www.attackingfootball.com/transfer-rumours/players/). Individual profiles use stable player identifiers in their URLs (for example, [a player profile](https://www.attackingfootball.com/transfer-rumours/players/q96755/)). The WordPress-facing implementation is maintained in [FPL-plugins](https://github.com/paddykeoghgoode/FPL-plugins), separately from this repository's collection and archive pipeline.

The reader-facing design direction is a compact, searchable player directory and clearer profile pages, taking inspiration from card-based football player pages without copying their branding. Priorities are player photos where licensed and available, current-club and position details only when verified, linked clubs, recent transfer reports, original publisher links, and a mobile-friendly timeline or news-card layout. Player watchlists should work without requiring registration, and search should tolerate accents in names. Keep uncertain reporting clearly labelled as rumours; multiple articles may repeat one underlying claim.

Avoid decorative aggregate totals (such as overall moves, reports and clubs) in the main hub header. Prefer useful navigation, search, filters and directly accessible player profiles. Do not put an individual's name into generic directory headings or shared UI copy.

**Release boundary:** A UI change in FPL-plugins is not automatically deployed by this repository. Verify the WordPress release and public pages independently before marking reader-facing work complete. Existing player URLs must remain functional if human-readable slugs are introduced; test redirects, canonicals, internal links and sitemaps.

## January window delivery checklist · 31 December 2026

Mark items complete after production verification. Keep the existing engine and WordPress data contracts compatible.

### P0 · Reliability and player pages

#### P0 implementation status and outstanding production checks

The four P0 checklist items below remain **unchecked until production acceptance**, not because all implementation is missing. The merged changes are documented in [FPL-plugins #250](https://github.com/paddykeoghgoode/FPL-plugins/pull/250) (player archive isolation and social URL) and [transfer-intelligence #101](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/101) (10,000-row/72-hour cap, scheduled translation, collect-only dispatch handler and Cloudflare Worker). PR #101 passed local/synthetic tests but explicitly did **not** perform live dispatch or publication; PR #250 also calls for post-release WordPress checks. Do not equate merged code with an enabled Worker or a successful public release.

**1. WordPress player routes — remaining checks (owner: WordPress deployment):**
- [ ] Confirm the relevant FPL-plugins release is deployed; clear WordPress, CDN and page caches before testing both cold and warm responses while logged out.
- [ ] Visit two known player profiles (including Amad and Rashford), an invalid player ID, and `/blog/`. Inspect rendered HTML, not just the visible page: exactly one player-profile H1, no blog listing above it, canonical and `og:url` both pointing to the actual profile, a genuine HTTP 404 for an unknown ID, and unchanged blog listing/canonical.
- [ ] Verify internal player links, old-ID URL compatibility/redirects where applicable, and sitemap entries. Capture URLs, response codes, canonical values and test date in a release note before ticking the parent item.

**2. Cloudflare collection and freshness — remaining checks (owner: infrastructure):**
- [ ] Follow [ops/README.md](ops/README.md): create/configure the Worker, provide a GitHub token with only the required repository permissions as a Cloudflare secret (never commit or paste it into logs), deploy the Worker and enable its cron trigger. Confirm the repository-dispatch event actually starts **collect-only** runs.
- [ ] Keep the existing GitHub Actions schedule as fallback until the new trigger is proven. Verify concurrent invocations cannot publish overlapping/stale writes; inspect Actions history for dispatch failures, queueing and run duration.
- [ ] Record trigger time, workflow start, publication commit and publicly visible snapshot time across several consecutive runs, including at least one failure/retry scenario. Configure and test stale-publication alert routing, threshold and acknowledgement; check Worker logs and GitHub API errors. Only mark complete when alerting and fallback have been demonstrated, not merely configured.

**Cloudflare access and deployment handoff (31 December 2026):** The account owner reports that Cloudflare is connected to ChatGPT, but Cloudflare tools were **not available to the assistant in this conversation**; the available plugin connection listing was empty and a Cloudflare plugin search returned no result. This does **not** prove Cloudflare is unconnected elsewhere in the owner's account, and no deployment, secret creation or production verification was performed here.

- [ ] In ChatGPT **Settings → Plugins**, check that Cloudflare is connected and enabled for the relevant workspace/chat. If it is connected elsewhere, establish access in a session that exposes Cloudflare deployment tools; do not assume a ChatGPT account connection grants repository/Worker deployment privileges.
- [ ] If no Cloudflare integration is exposed, use the manual instructions in [ops/README.md](ops/README.md) from the owner's authenticated Cloudflare account. Confirm the configured Worker name and cron schedule against the repository before deployment.
- [ ] Store the GitHub token **only** as a Cloudflare Worker secret named `GITHUB_TOKEN`, with narrowly scoped repository permissions. **Never paste credentials into chat, README, source code, issues, command output or logs.** Do not treat a token existing in GitHub as proof it is configured in Cloudflare.
- [ ] Deploy the Worker, enable the five-minute watchdog trigger and verify at least one successful `collect-only` dispatch through GitHub Actions. Check Worker logs, Action run type, publication timestamps, fallback and stale alerts as detailed above.
- [ ] After obtaining access or completing manual deployment, record evidence and the deployed Worker/commit in a dated verification note. Until then, keep **Collection** P0 unchecked.

**3. Translation — remaining checks (owner: pipeline operations):**
- [ ] Confirm the independent scheduled translation workflow runs automatically in production and does not delay or block collect-only publication. Inspect queue bounds, retry/backoff behaviour and cached-translation reuse.
- [ ] Capture before/after counts of non-English reports with missing English headlines **by language**, plus newly translated, failed and deferred counts across multiple scheduled cycles. Check a sample of published English text against its source.
- [ ] Simulate or observe a translation failure and verify the collection/publishing pipeline still completes and untranslated original-language content remains available. Do not tick the parent based only on the existence of the schedule.

**4. Retention and pagination — remaining checks (owner: data pipeline + WordPress):**
- [ ] Inspect several production snapshots during a busy period: oldest/newest report timestamps, number of rows within the intended rolling 72-hour window, any cap-driven drops and compressed/uncompressed payload size. The implementation allows **up to 10,000 rows**, but that alone does not prove a full 72-hour window under peak load.
- [ ] Verify overflow is logged and alertable, and that data-contract compatibility and WordPress reader pagination still work with large datasets; test next-page navigation and load time rather than returning all reports at once.
- [ ] Repeat at or above the observed peak ingest rate (or use a representative staging replay) and document evidence that the full window survives, or explicitly record any remaining capacity limit before checking off the parent.

**Sign-off rule:** For each parent P0 checkbox, add a dated production-verification note (environment, deployed version/commit, sample run or URL, observed result and remaining issues). If an acceptance criterion fails or cannot be measured, leave it unchecked.

- [ ] WordPress · isolate player requests from the posts archive. Check Amad and Rashford logged out with warm and cold caches. Require one profile H1, no blog feed, matching canonical and og:url, a real 404 for unknown IDs and an unchanged blog.
- [ ] Collection · trigger collect-only runs from Cloudflare, retain a fallback schedule, avoid overlapping writers and alert on stale publication. Compare trigger, start, publish and public snapshot times.
- [ ] Translation · schedule a bounded independent queue, reuse translations, prioritise new reports and measure untranslated counts by language. Translation failures must leave collection available.
- [ ] Retention · protect the 72-hour report window under peak load. Measure oldest retained report, dropped rows and payload size. Keep reader responses paginated.

### P1 · Reader experience and coverage

**Verified completed groundwork (merged into main):**

- [x] Separate collection from maintenance work and reduce maintenance batch contention ([#91](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/91)).
- [x] Prioritise six club desks for source checks ([#92](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/92)).
- [x] Prioritise uncached articles and improve missing publisher byline recovery ([#93](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/93)).
- [x] Reuse parsed RSS responses when a successful feed response is unchanged ([#94](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/94)).

**Still open:** The broader checklist items below require end-to-end verification, including the deployed WordPress experience. A merged implementation alone does not establish that all acceptance criteria passed.

- [ ] Group verified players before pagination. Keep stage, time and publisher counts per destination. Show headline and direct profile link, collapse details and empty stats, move signup after five cards.
- [ ] Add multilingual stage tests for submitted, planned, denied and rejected bids. Hide unknown badges. Clean CDATA, redirect the old Palace slug and distinguish capped counts.
- [ ] Audit failures and unmatched clubs before expanding feeds. Pilot local and official sources for Wolves, Wrexham, Brentford, Fulham, Hull and Coventry. Measure unique claims and false matches per source. See [feed audit](JANUARY-AUDIT.md).
- [ ] Add club incoming, outgoing and confirmed views. Lead profiles with destinations and recent changes. Group repeated quotes, distinguish publishers from original sources and preserve conflicting claims.

### Follow-up

- [ ] Add watchlists, changes since last visit, opt-in alerts, confirmed transfers and FPL links.
- [ ] Track historical outcomes before publishing source accuracy. Monitor freshness, queue depth, duplicate rates, club coverage and feed health in admin.

## Transfer Intelligence roadmap · 30 December 2026

[Shared priorities](https://github.com/paddykeoghgoode/FPL-plugins/issues/45) · [Engine compatibility](https://github.com/paddykeoghgoode/af-processing-engine/issues/37)

**On main.** [#91](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/91) separated collection and maintenance work. [#92](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/92) and [#93](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/93) prioritised six club desks and improved bylines. [#94](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/94) reuses parsed RSS when the response is unchanged. Measure fresh reporting separately from successful requests.

### P0 · Prove coverage and profile continuity

- [ ] **P0-04 · Audit two scheduled [collections](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/collect.yml).** Record run URLs, UTC observation times and counts by club and publisher. Separate failed, stale, undated and recent feeds from distinct accepted articles. Compare the six priority desks with the other clubs. Trace a failed feed through recovery and confirm Club Hubs shows the correct last good edition while stale.
- [ ] **P0-07 · Reconcile [historical PR #2](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/2) with main.** Main already tests [10,001 registry entries](tests/test_registry_retention.py) and [permanent paginated history](tests/test_permanent_archive.py). Replay arrivals, departures and unclassified reports across club and player pages. Confirm aliases resolve to the same player in Club Hubs, including a club change. Isolate any missing behaviour before deciding what to keep from the PR.
- [ ] Run the [Python and Node suites](#tests) and supply current and previous snapshots to the WordPress tests. Include a conflicting player ID and a truncated page. Verify rejection preserves the last valid timeline and a valid retry restores it.

### P1 · Publish repeatable coverage figures

- [ ] Reconcile [historical PR #54](https://github.com/paddykeoghgoode/af-transfer-intelligence/pull/54) with this checklist. Keep its 24 December baseline dated. Generate counts after collection and [verification](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/verify-players.yml) with source revision, UTC time and denominators. Separate verified identities from current squad membership, ambiguous names, stale squads, licensed photos and published files.
- [ ] Prioritise gaps by missing club coverage and unresolved reports. Check loan and parent club separately. Before indexing profiles, verify canonical links, attribution, photos and mobile timelines on an approved installation.

**2026-12-27T09:58:49Z · AF-07.02 / AF-07.03 — Deduplicate articles and align FPL roster IDs**

Live reports and archive shards share an HTTPS article key. Tracking parameters, fragments, www and trailing slashes are ignored. Club coverage and meaningful query values remain separate. Existing archive collisions keep the earliest observation. Headline filtering still applies. Syndication across unrelated domains is not evidence of independence.

Official roster and profile records now carry player_id (fpl:2026-27:N), player_code, club_id (fpl:2026-27:team:N) and club_code from the same bootstrap. The club is current at observation time. Never use it to reconstruct past fixture sides. Temporary player codes are excluded. Both producers mirror fpl_identity.py and the same test vector. Run python3 -m unittest discover -s tests.

**AF-07.01 / AF-07.04 / AF-07.05 / AF-07.08 · 2026-12-27T09:54:41Z**

RSS collection now records attempts, error type on failure, and the newest usable entry time per endpoint. Existing status and report counts are unchanged. Freshness describes the first 80 entries at collection time, before football filters. A titled HTTPS entry dated within three days (allowing ten minutes of clock skew) counts as recent. Older entries are stale. Missing usable dates give unknown. These fields do not establish live coverage or publisher reliability.

One retry after one second is allowed for transient connection failures and HTTP 408/502/503/504 without Retry-After. If no feed has a recent entry, collection exits unsuccessfully and preserves the previous edition. Successful collections replace data.json atomically. Run python3 -m unittest discover -s tests offline. To roll back, revert the collector change and rerun collection. There is no migration.

**Updated 2026-12-27T05:01:09Z UTC**

Player matching considers up to 16 qualifying paragraphs. The first six may support a reported destination when the player and club are explicitly linked. The parser also reads headline, author and description from a single article in JSON-LD. It ignores JSON-LD article bodies. Descriptions extracted from article pages are capped at 25 words.

A publisher article can fill a missing destination for an exact URL, headline and player match for up to seven days. The cache keeps club names and the matching headline, never the paragraphs. A linked report can appear on another club page only with a fresh, matching roster identity for the origin. A shortlist alone cannot establish the selling club. Article enrichment still observes robots.txt, one request per publisher host per batch and the existing 12-article budget.

Run `python3 check_sources.py` before promoting new desks. For URLs absent from the saved edition, the audit counts recent transfer headlines and the distinct article URLs missing from that edition. Counts can overlap across clubs. Multiple sections of one publisher are one source. Family references and split club headlines have additional checks. Run python -m unittest discover -s tests to check the examples.

### Previous release

**Transfer hub · Code updated 2026-12-27T04:33:33Z** · [Commit 8cf78dd](https://github.com/paddykeoghgoode/af-transfer-intelligence/commit/8cf78dd5e99fd1576e85dd6d4a60aaa06699cc17)

Added 34 RSS feeds that returned recent articles during checks on 27 December, including the replacement Brighton feed. The collector now has 410 configured endpoints before discovery. Run `python3 check_sources.py` for a read-only check of these feeds. Each line shows the URL, status, distinct articles, transfer articles and article hosts.

A named transfer with supported endpoints can appear on both clubs’ pages. The original source and publication time stay attached. Each additional club gets at most 24 linked reports per snapshot, newest first. Identical article links, ambiguous routes, questions, denials, contracts and opinion pieces cannot create extra cards through this process.

**Transfer hub · Code updated 2026-12-26T23:35:04Z** · [Commit 8e91a28](https://github.com/paddykeoghgoode/af-transfer-intelligence/commit/8e91a285e1e605c01a665be0fb5946d7dc6bafb9)

The collector rechecks retained news for January exits, renewed interest and approaches. Explicit player wording helps distinguish targets from incidental mentions. Duplicate headlines now keep the newest publication time across time zones. The dashboard still prioritises transfers within the 10,000-record limit.

**Global football. Local sources.**

AF Transfer Intelligence is a multilingual football news and transfer-reporting dashboard that brings together international publishers, local club coverage and emerging transfer stories in one searchable interface. It is designed to help readers discover reporting beyond the English-language football news cycle while keeping every article attributed to its original source.

[Open the dashboard](https://paddykeoghgoode.github.io/af-transfer-intelligence/) · [Collection workflow](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/collect.yml)

[![Collect and publish](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/collect.yml/badge.svg)](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/collect.yml)

[Coverage figures and development roadmap](COVERAGE.md) — dated baseline, outstanding work and source links.

## Improve coverage — run the relevant workflow

For current baseline figures and remaining work, see [COVERAGE.md](COVERAGE.md). The figures there are dated, not live.

| Metric or task | Workflow |
| --- | --- |
| Verified player identities | [Verify Players](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/verify-players.yml) |
| Wikipedia squad coverage and freshness | [Verify Players](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/verify-players.yml) |
| Wikidata identities and image discovery | [Verify Players](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/verify-players.yml) |
| Photograph licence metadata, downloads and publication | [Verify Players](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/verify-players.yml) |
| RSS collection and publisher discovery | [Collect and Publish](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/collect.yml) |
| Transfer reports, translation and historical archives | [Collect and Publish](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/collect.yml) |
| Club Hubs regression checks and releases | [FPL Plugins Actions](https://github.com/paddykeoghgoode/FPL-plugins/actions) |

To manually accelerate squad, identity or photograph coverage, open **Verify Players**, choose **Run workflow**, select `main` and start the run. Use **Collect and Publish** for RSS and reporting. Both transfer workflows share a concurrency group; avoid queuing many runs at once. Successful runs do not guarantee increases in every metric. Check logs and the [published photograph index](https://paddykeoghgoode.github.io/af-transfer-intelligence/player-photos/index.json) for actual output.

## Features

| Feature | What it does |
| --- | --- |
| Discover | Surfaces transfer reports from a variety of publishers, prioritising non-English sources. |
| Transfer wire | Browse breaking transfer reports, latest headlines, transfer rumours and general club news. |
| Manchester United | Dedicated coverage alongside searchable club and player profiles across football. |
| Player reporting profiles | Ranked directory, unique report and publisher counts, clubs mentioned, languages, earliest/latest dated coverage, monthly activity and a filterable historical reporting timeline. Follow a player or open profiles directly from a transfer headline. |
| Transfer history | Retains eligible reports without a default age or row limit in monthly archive files, independently of the three-day live wire. |
| Underground rumours & Uncovered | Explore international transfer reporting and stories for which no English-language match has been detected. |
| Search & filters | Find reports by headline, player or club; filter by language, publisher, country and league. |
| Translation | Read available English headline translations or switch to the original language. |
| Story intelligence | View related-report counts, the earliest detected source and attributed journalists where available. |
| Personalisation | Follow players and clubs, save stories, favourite or hide publishers, and filter for unseen reports. Preferences are stored in the browser. |
| Source discovery | Browse newly validated publishers, choose a random publisher and discover local football reporting. |
| RSS Monitor | Inspect collection freshness, feed reachability, article counts, translation coverage and discovery results. |

## How it works

```mermaid
flowchart LR
    A[Configured RSS and Atom feeds] --> C[Collect]
    B[Publisher discovery and validation] --> C
    C --> D[Translate headlines]
    D --> E[Enrich and group reports]
    E --> F[data.json]
    F --> G[Three-day live wire]
    E --> H[Monthly transfer archive]
    H --> I[Historical player profiles]
    F --> I
```

1. **Discover** — probes candidate publisher domains for relevant, recent RSS or Atom feeds and stores validation results.
2. **Collect** — fetches configured and discovered feeds in parallel, filters match-related noise, normalises article links, tags clubs and deduplicates reports.
3. **Translate** — caches available English headline translations via an optional HTTPS translation service or offline Argos Translate models.
4. **Enrich** — assigns approximate country and league labels, identifies possible player names and groups potentially related reports.
5. **Archive** — merges eligible transfer reports into durable monthly files, deduplicates overlaps and retains the earliest observed collection timestamp.
6. **Publish** — saves the live snapshot and history together and deploys a static dashboard to GitHub Pages.

The collector retains reports from the previous three days, up to 10,000 report records per snapshot. GitHub Actions targets RSS every five minutes and discovery at minutes 7, 22, 37 and 52. Each discovery batch checks up to ten candidates and three additional topical sources, subject to existing cooldowns. Manchester United, Chelsea, Arsenal, Liverpool, Barcelona and Real Madrid get first access to available discovery slots and earlier RSS dispatch. Every active feed still runs. Article enrichment targets minutes 12, 27, 42 and 57. [Translation](.github/workflows/translate.yml) targets minutes 9, 29 and 49 in its own concurrency group. Collection reads the resulting cache on the next run. The optional [Cloudflare watchdog](ops/README.md) requires separate deployment. Snapshot publishing runs share a concurrency group to prevent competing snapshot writes; long maintenance runs may delay or replace pending runs. Actual refresh times depend on Actions availability and job duration. The dashboard checks for an updated snapshot every 30 seconds.

## Repository structure

| File | Purpose |
| --- | --- |
| [`index.html`](index.html) | Frontend dashboard using HTML, CSS and vanilla JavaScript. |
| [`profiles.js`](profiles.js) | Builds player reporting profiles and deduplicated timelines from reporting data in the browser. |
| [`history.py`](history.py) | Maintains a deduplicated transfer archive and optionally recovers real historical snapshots from Git. |
| [`history.js`](history.js) | Loads monthly archive files on demand, merges them with the current live reports and filters by time window. |
| [`history/index.json`](history/index.json) | Archive manifest, coverage dates, article counts and content hashes for the monthly data files. |
| [`history/`](history/) | Monthly public report-metadata files, generated by the collection workflow. |
| [`collect.py`](collect.py) | RSS/Atom collection, transfer classification, club tagging and deduplication. |
| [`discover.py`](discover.py) | Discovers and validates candidate news feeds. |
| [`translate.py`](translate.py) | Headline translation and translation-cache management. |
| [`enrich.py`](enrich.py) | Country and league tagging, possible-player extraction and related-story grouping. |
| [`discovery-domains.txt`](discovery-domains.txt) | Candidate publisher domains for discovery. |
| [`discovery-state.json`](discovery-state.json) | Persisted feed discovery and validation state. |
| [`translation-cache.json`](translation-cache.json) | Cached English headline translations. |
| [`data.json`](data.json) | Generated snapshot of reports, sources and collection metadata. |
| [`.github/workflows/collect.yml`](.github/workflows/collect.yml) | Scheduled collection, offline checks, snapshot commits and GitHub Pages deployment. |
| [`tests/`](tests/) | Network-free tests of RSS parsing/classification, club tags and player report grouping. |

## Run locally

### View the dashboard

With Git and Python 3.11 installed:

```bash
git clone https://github.com/paddykeoghgoode/af-transfer-intelligence.git
cd af-transfer-intelligence
python3 -m http.server 8000
```

Open [http://localhost:8000](http://localhost:8000) in your browser. The checked-in `data.json` snapshot is sufficient to view the dashboard; no frontend build or API server is required.

### Refresh the data

Run the pipeline from the repository root with internet access:

```bash
python3 discover.py
python3 collect.py
python3 translate.py
python3 enrich.py
python3 history.py
```

Discovery, collection and enrichment use the Python standard library. Translation is best-effort; headlines remain in their original language when a translation is unavailable.

For offline translation, the publishing workflow installs the following optional dependencies (language models are downloaded as needed):

```bash
python3 -m pip install 'torch==2.5.1' --index-url https://download.pytorch.org/whl/cpu
python3 -m pip install argostranslate==1.9.6
```

Alternatively, configure an HTTPS translation service compatible with the `/translate` request used by `translate.py`.

| Environment variable | Purpose | Default |
| --- | --- | --- |
| `AF_TRANSLATE_URL` | Optional HTTPS translation service base URL. | Offline translation |
| `AF_TRANSLATE_KEY` | Optional translation service API key. | Unset |
| `AF_DISCOVERY_BATCH` | Number of candidate domains to probe per discovery run. | `120` |
| `AF_EXTRA_BATCH` | Number of reachable publishers to probe for additional topical feeds. | `24` |

Use environment variables locally or GitHub Actions repository secrets for translation service credentials. Do not commit API keys.

## Deployment

The project uses **GitHub Actions and GitHub Pages**, with no separate application server or database. The `Collect and publish` workflow can also be started manually from the [Actions tab](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions). It collects and enriches the latest snapshot, validates and updates the historical archive, commits the generated data and history together to `main`, and publishes the dashboard, JavaScript, live snapshot and monthly archive to Pages. A failed archive save stops deployment rather than silently publishing a history that may be lost.

For a stale or unavailable snapshot, check the dashboard's RSS Monitor and the workflow run logs.

## Player reporting profiles

Open **Players** to browse retained transfer reports, ranked by distinct articles. Select all retained reports, the last 90 days, 30 days or 7 days. Search by name or mentioned club, or filter by language, country, league or publisher. Each player profile includes:

- Distinct article and publisher-domain counts (one article can mention multiple clubs without inflating the profile total).
- Club mentions and publisher-language coverage, along with earliest and latest dated reports, when available the first collected timestamp, and links back to the original articles.
- Monthly reporting frequency, including intervening months with no retained matched reports.
- A chronological transfer-report timeline, with the same filters and save controls as the transfer wire.
- A follow control stored in the browser; followed names remain accessible when no recent reports match.

Profiles use exact known-name matches and possible names extracted from original or translated headlines, with accent/case normalisation, basic name validation and reporter/club-name filtering. They are **reporting profiles, not verified player records**: no age, position, current club, valuation or confirmed transfer status is assumed. The default profile covers all retained transfer reports. Time ranges are relative to the latest available snapshot, not an assurance of complete coverage over the selected period.

## Long-term transfer history

The live news wire still retains up to three days of reports. The separate historical archive has no default age or row limit. Multiple club tags for one article are retained but do not inflate its distinct article count. Profiles lazily load monthly shards and merge current articles with matching historical records, rather than downloading a large archive on every live refresh.

The initial archive was seeded from 18 real collection snapshots in this repository's Git history on 20 December 2026. After rechecking eligible transfer classification, that backfill recovered 623 distinct articles (762 club-tagged records) with publication dates from 17 to 20 December 2026. The newest available snapshot was also merged before rollout; current counts and coverage are recorded in [the archive manifest](history/index.json). No earlier months were invented; the archive will grow with subsequent successful collection runs.

To refresh the archive from a collected snapshot:

```bash
python3 history.py
```

If rebuilding an archive, the optional `--backfill` flag revisits up to 350 available historical `data.json` revisions, excluding illustrative/demo data:

```bash
python3 history.py --backfill
```

Each monthly JSON file is content-hashed in the manifest, validated before a subsequent write, and only rewritten when its records change. The workflow saves and publishes the manifest and shards together. Reports that have aged out or been removed by the cap are pruned. Original publisher links, headline translations and the earliest observed snapshot timestamp are preserved where available; no player biography or verified transfer outcome is inferred.

## Publisher coverage

The configured feeds include additional transfer and football endpoints from Eyefootball, Maxifoot, Le Monde, myKhel, The Hindu, She Kicks, WSL Full-Time, Our Game Magazine, Scottish Women's Football and the Guardian's women's football and Championship feeds. Further candidate domains have been prioritised in the discovery queue, with a focus on Ireland, Canada, African and Asian football and women's football, including Extratime, Northern Tribune, Pepeta and Her Football Hub.

Feed reachability, article relevance and discovery validation are checked at collection time. A configured feed or candidate domain is **not** a guarantee that the publisher's endpoint is currently reachable. Check **RSS Monitor** for observed results. Additional domestic club tags and regional/competition labels support finding these reports.

## Tests

Run offline checks before changing feed or profile logic (Python 3 and Node.js required):

```bash
python3 -m unittest discover -s tests
node --test tests/*.js
```

These checks also run in the publishing workflow. Tests include archive retention, canonical URL deduplication, shard integrity, cached loading, and simulated dashboard navigation between live news and older player reports.

## Data and editorial limitations

- AF is an aggregator of attributed public reporting, not a transfer confirmation service. Rumours are not verified deals.
- Source coverage depends on accessible publisher feeds; individual feeds may fail or omit articles.
- Country classifications are inferred from known publisher domains or their suffixes, and competition labels from mapped clubs and headline/source cues. They are not exhaustive.
- Player extraction, related-story matching and English-language coverage detection use heuristics. The earliest dated report is the earliest publication date within retained coverage, not necessarily the origin of a story. The first-collected timestamp reflects when an available snapshot contained the item, not when it was originally published.
- Machine-translated headlines may contain errors. Consult the linked original publication for context and accuracy.

## Contributing

Suggestions for additional football publishers, RSS feeds, club mappings, language coverage and improvements to report classification are welcome via [GitHub Issues](https://github.com/paddykeoghgoode/af-transfer-intelligence/issues) or pull requests.

To propose a new publisher, include its domain, feed URL (if known), language and the football or transfer coverage it provides.

---

AF Transfer Intelligence — follow the reporting, not just the headlines.

### Player move histories

Each player archive page can include a `moves` array. The list covers the whole retained archive even on page two or when reading oldest first. Each summary has a destination, an optional reported origin, the latest report stage and date, first report date, distinct article count, publisher domain count and an optional dated price with its own source. A quoted bid can be rejected. An agreement is still a publisher claim.

Use the returned key to read `archive-index/players/<archive key>/move-<key>-<page>.json` in newest-first blocks of 100. Only keys returned by the player's current archive are valid. The general archive still contains reports without an identifiable destination. Names, club tags and current squads alone do not establish a move. Extraction uses explicit English wording in the original headline or publisher description and excludes translated text, ambiguous subjects and predictions. Multiple outlets can cite one source.
