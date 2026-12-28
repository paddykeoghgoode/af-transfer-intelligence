"""Premier League 2026/27. Exact publisher sections, never host-wide club tags."""
# Club, Mirror section, CaughtOffside section, independent desk.
SECTIONS = (
    ('Arsenal','arsenal-fc','arsenal','dailycannon.com/feed/'),
    ('Aston Villa','aston-villa-fc','aston-villa','underagaslitlamp.com/feed/'),
    ('Bournemouth','afc-bournemouth','bournemouth','bournemouth.vitalfootball.co.uk/feed/'),
    ('Brentford','brentford-fc','brentford','www.beesunited.org.uk/feed/'),
    ('Brighton','brighton-and-hove-albion-fc','brighton-and-hove-albion','thebrightonbase.news/feed/'),
    ('Chelsea','chelsea-fc','chelsea','www.talkchelsea.net/feed/'),
    ('Coventry City','coventry-city-fc','coventry-city','www.skybluesblog.co.uk/feed/'),
    ('Crystal Palace','crystal-palace-fc','crystal-palace','www.wearepalace.uk/feed/'),
    ('Everton','everton-fc','everton','www.goodisonnews.com/feed/'),
    ('Fulham','fulham-fc','fulham','www.fulhamish.co.uk/feed/'),
    ('Hull City','hull-city-fc','hull-city','www.hulldailymail.co.uk/all-about/hull-city-transfer-news?service=rss'),
    ('Ipswich Town','ipswich-town-fc','ipswich-town','www.twtd.co.uk/rss/'),
    ('Leeds United','leeds-united-fc','leeds-united','motleedsnews.com/feed/'),
    ('Liverpool','liverpool-fc','liverpool','www.thisisanfield.com/category/transfer-rumours/feed/'),
    ('Manchester City','manchester-city-fc','manchester-city','www.manchestercity.news/feed/'),
    ('Manchester United','manchester-united-transfer-news','manchester-united','thepeoplesperson.com/category/man-utd-transfer-news/feed/'),
    ('Newcastle United','newcastle-united-fc','newcastle-united','www.themag.co.uk/feed/'),
    ('Nottingham Forest','nottingham-forest-fc','nottingham-forest','www.nottinghamforest.news/feed/'),
    ('Sunderland','sunderland-afc','sunderland','www.sunderlandafc.news/feed/'),
    ('Tottenham','tottenham-hotspur-fc','tottenham-hotspur','tottenhamhotspurnews.com/feed/'),
)


def league_desks():
    for team, mirror, tag, local in SECTIONS:
        yield 'Mirror Football', f'https://www.mirror.co.uk/all-about/{mirror}?service=rss', team
        yield 'CaughtOffside', f'https://www.caughtoffside.com/tags/premier-league/{tag}/feed/', team
        yield local.split('/')[0].removeprefix('www.'), 'https://' + local, team
