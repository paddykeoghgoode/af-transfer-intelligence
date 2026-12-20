# AF | Transfer Intelligence

**Global football. Local sources.**

AF Transfer Intelligence is a multilingual football news and transfer-reporting dashboard that brings together international publishers, local club coverage and emerging transfer stories in one searchable interface. It is designed to help readers discover reporting beyond the English-language football news cycle while keeping every article attributed to its original source.

[Open the dashboard](https://paddykeoghgoode.github.io/af-transfer-intelligence/) · [Collection workflow](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/collect.yml)

[![Collect and publish](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/collect.yml/badge.svg)](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/collect.yml)

## Features

| Feature | What it does |
| --- | --- |
| Discover | Surfaces transfer reports from a variety of publishers, prioritising non-English sources. |
| Transfer wire | Browse breaking transfer reports, latest headlines, transfer rumours and general club news. |
| Manchester United | Dedicated coverage alongside searchable club and player profiles across football. |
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
    F --> G[Static dashboard]
```

1. **Discover** — probes candidate publisher domains for relevant, recent RSS or Atom feeds and stores validation results.
2. **Collect** — fetches configured and discovered feeds in parallel, filters match-related noise, normalises article links, tags clubs and deduplicates reports.
3. **Translate** — caches available English headline translations via an optional HTTPS translation service or offline Argos Translate models.
4. **Enrich** — assigns approximate country and league labels, identifies possible player names and groups potentially related reports.
5. **Publish** — writes a JSON snapshot and deploys a static HTML dashboard to GitHub Pages.

The collector retains reports from the previous three days, up to 3,500 report records per snapshot. GitHub Actions is scheduled every 10 minutes (at minutes 7, 17, 27, 37, 47 and 57 of each hour); actual refresh times depend on Actions availability and job duration. The dashboard checks for an updated snapshot every minute.

## Repository structure

| File | Purpose |
| --- | --- |
| [`index.html`](index.html) | Frontend dashboard using HTML, CSS and vanilla JavaScript. |
| [`collect.py`](collect.py) | RSS/Atom collection, transfer classification, club tagging and deduplication. |
| [`discover.py`](discover.py) | Discovers and validates candidate news feeds. |
| [`translate.py`](translate.py) | Headline translation and translation-cache management. |
| [`enrich.py`](enrich.py) | Country and league tagging, possible-player extraction and related-story grouping. |
| [`discovery-domains.txt`](discovery-domains.txt) | Candidate publisher domains for discovery. |
| [`discovery-state.json`](discovery-state.json) | Persisted feed discovery and validation state. |
| [`translation-cache.json`](translation-cache.json) | Cached English headline translations. |
| [`data.json`](data.json) | Generated snapshot of reports, sources and collection metadata. |
| [`.github/workflows/collect.yml`](.github/workflows/collect.yml) | Scheduled collection, snapshot commits and GitHub Pages deployment. |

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

The project uses **GitHub Actions and GitHub Pages**, with no separate application server or database. The `Collect and publish` workflow can also be started manually from the [Actions tab](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions). It collects and enriches the latest snapshot, attempts to commit generated data back to `main`, and publishes `index.html` and `data.json` to Pages.

For a stale or unavailable snapshot, check the dashboard's RSS Monitor and the workflow run logs.

## Data and editorial limitations

- AF is an aggregator of attributed public reporting, not a transfer confirmation service. Rumours are not verified deals.
- Source coverage depends on accessible publisher feeds; individual feeds may fail or omit articles.
- Country classifications are inferred from publisher domain suffixes and league classifications from mapped clubs. They are not exhaustive.
- Player extraction, related-story matching and English-language coverage detection use heuristics. The earliest detected source is the earliest within the collected data, not necessarily the origin of a story.
- Machine-translated headlines may contain errors. Consult the linked original publication for context and accuracy.

## Contributing

Suggestions for additional football publishers, RSS feeds, club mappings, language coverage and improvements to report classification are welcome via [GitHub Issues](https://github.com/paddykeoghgoode/af-transfer-intelligence/issues) or pull requests.

To propose a new publisher, include its domain, feed URL (if known), language and the football or transfer coverage it provides.

---

AF Transfer Intelligence — follow the reporting, not just the headlines.
