"""Premier League 2026/27. Exact publisher sections, never host-wide club tags."""
# Club, Mirror section, CaughtOffside section, independent desk.
SECTIONS = (
    ('Arsenal', 'arsenal-fc', 'arsenal', 'dailycannon.com/feed/'),
    ('Aston Villa', 'aston-villa-fc', 'aston-villa', None),
    ('Bournemouth', 'afc-bournemouth', 'bournemouth', 'bournemouth.vitalfootball.co.uk/feed/'),
    ('Brentford', 'brentford-fc', None, None),
    ('Brighton', 'brighton-and-hove-albion-fc', None, None),
    ('Chelsea', 'chelsea-fc', 'chelsea', 'www.talkchelsea.net/feed/'),
    ('Coventry City', 'coventry-city-fc', None, None),
    ('Crystal Palace', 'crystal-palace-fc', None, None),
    ('Everton', 'everton-fc', 'everton', None),
    ('Fulham', 'fulham-fc', None, 'www.fulhamish.co.uk/feed/'),
    ('Hull City', 'hull-city-fc', 'hull-city', 'www.hulldailymail.co.uk/all-about/hull-city-transfer-news?service=rss'),
    ('Ipswich Town', 'ipswich-town-fc', None, None),
    ('Leeds United', 'leeds-united-fc', None, 'motleedsnews.com/feed/'),
    ('Liverpool', 'liverpool-fc', 'liverpool', None),
    ('Manchester City', 'manchester-city-fc', 'manchester-city', None),
    ('Manchester United', 'manchester-united-transfer-news', None, 'thepeoplesperson.com/category/man-utd-transfer-news/feed/'),
    ('Newcastle United', 'newcastle-united-fc', 'newcastle-united', None),
    ('Nottingham Forest', 'nottingham-forest-fc', None, 'www.nottinghamforest.news/feed/'),
    ('Sunderland', 'sunderland-afc', None, None),
    ('Tottenham', 'tottenham-hotspur-fc', 'tottenham-hotspur', None),
)


def league_desks():
    for team, mirror, tag, local in SECTIONS:
        yield 'Mirror Football', f'https://www.mirror.co.uk/all-about/{mirror}?service=rss', team
        if tag:
            yield 'CaughtOffside', f'https://www.caughtoffside.com/tags/premier-league/{tag}/feed/', team
        if local:
            yield local.split('/')[0].removeprefix('www.'), 'https://' + local, team
