"""Public alternatives observed in both 28 December collections. Same publisher, not necessarily the same section."""
# Alternatives can cover a different section. Keep publisher coverage and URL
# recovery separate and never copy last_success across endpoints.
ALTERNATIVES = {
    'https://www.twtd.co.uk/rss': 'https://www.twtd.co.uk/rss/news',
    'https://www.efotbal.cz/rss': 'https://www.efotbal.cz/rss/news.xml',
    'https://www.ghanasoccernet.com/feed': 'https://ghanasoccernet.com/category/transfers/feed/',
    'https://www.foot-national.com/rss': 'https://www.foot-national.com/rss/ligue-1.html',
    'https://www.estadiodeportivo.com/rss/': 'https://www.estadiodeportivo.com/sitemaps/rss.xml',
    'https://www.ajaxshowtime.com/rss': 'https://www.ajaxshowtime.com/sitemap/news.xml',
    'https://www.fr12.nl/rss': 'https://www.fr12.nl/sitemap/news.xml',
    'https://www.gazzetta.gr/rss.xml': 'https://gazzetta.gr/football/rss',
    'https://www.footballtoday.com/feed/': 'https://footballtoday.com/category/transfer-news/feed/',
    'https://westhamworld.co.uk/feed': 'https://westhamworld.co.uk/sitemap/news.xml',
    'https://cityxtra.co.uk/feed/': 'https://cityxtra.co.uk/rss/CITYXTRA/full',
    'https://bulinews.com/rss': 'https://bulinews.com/feed/',
    'https://www.fichajes.net/rss/inglaterra': 'https://www.fichajes.net/rss.xml',
    'https://www.areanapoli.it/rss/rss.xml': 'https://www.areanapoli.it/rss/feed/Calciomercato.xml',
}

# Same-publisher RSS routes verified by the source checks. Keep each
# endpoint's own health history and deduplicate existing general routes.
RETIRED = {
    'https://www.twtd.co.uk/rss': ('TWTD','English'),
    'https://www.efotbal.cz/rss': ('efotbal.cz','Czech'),
    'https://www.fichajes.net/rss/inglaterra': ('Fichajes','Spanish'),
    'https://www.footballtoday.com/feed/': ('Football Today','English'),
    'https://bulinews.com/rss': ('Bundesliga News','English'),
    'https://www.foot-national.com/rss': ('foot-national.com', 'French'),
    'https://www.estadiodeportivo.com/rss/': ('estadiodeportivo.com', 'Spanish'),
    'https://www.ajaxshowtime.com/rss': ('ajaxshowtime.com', 'Dutch'),
    'https://www.fr12.nl/rss': ('fr12.nl', 'Dutch'),
    'https://www.gazzetta.gr/rss.xml': ('gazzetta.gr', 'Greek'),
    'https://westhamworld.co.uk/feed': ('West Ham World', 'English'),
    'https://cityxtra.co.uk/feed/': ('City Xtra', 'English'),
}


def active_feeds(feeds, key):
    old = {key(url) for url in RETIRED}
    for url, (name, language) in RETIRED.items():
        yield name, language, ALTERNATIVES[url]
    for feed in feeds:
        if key(feed[2]) not in old:
            yield feed
