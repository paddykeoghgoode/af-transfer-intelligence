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


# These sections yielded additional distinct transfer articles in the RSS audit.
# Use the same publisher label across sections. The section is never route evidence.
WITNESS = (
    ('arsenal','Arsenal'), ('chelsea','Chelsea'), ('liverpool','Liverpool'),
    ('manchester-united','Manchester United'), ('brentford','Brentford'),
    ('brighton','Brighton'), ('crystal-palace','Crystal Palace'), ('everton','Everton'),
    ('manchester-city','Manchester City'), ('nottingham-forest','Nottingham Forest'),
    ('tottenham-hotspur','Tottenham'),
)


def league_desks():
    for slug,team in WITNESS:
        yield 'Sport Witness','https://sportwitness.co.uk/category/premier-league/'+slug+'/feed/',team
    for team, label, host in INDEPENDENTS:
        yield label, 'https://' + host + '/feed/', team
    for team, mirror, tag, local in SECTIONS:
        yield 'Mirror Football', f'https://www.mirror.co.uk/all-about/{mirror}?service=rss', team
        if tag:
            yield 'CaughtOffside', f'https://www.caughtoffside.com/tags/premier-league/{tag}/feed/', team
        if local:
            yield local.split('/')[0].removeprefix('www.'), 'https://' + local, team


# Club publications with recent usable items in the independent publisher audit.
# A common network is one editorial family when assessing corroboration.
INDEPENDENTS = (
    ('Arsenal','Le Grove','le-grove.co.uk'),
    ('Arsenal','Now Arsenal','www.nowarsenal.com'),
    ('Aston Villa','Vital Villa','astonvilla.vitalfootball.co.uk'),
    ('Brentford',"Nick Bruzon’s Last Word",'nickbruzonslastword.wordpress.com'),
    ('Brentford','Vital Brentford','brentford.vitalfootball.co.uk'),
    ('Chelsea','Chelsea News Blog','www.chelseanews.com/blog'),
    ('Coventry City','Sideways Sammy','sidewayssammy.com'),
    ('Crystal Palace','The Eagles Beak','theeaglesbeak.com'),
    ('Crystal Palace','Vital Palace','palace.vitalfootball.co.uk'),
    ('Everton','The Toffee Blues','www.thetoffeeblues.com'),
    ('Everton','Vital Everton','everton.vitalfootball.co.uk'),
    ('Everton','Everton News','www.everton.news'),
    ('Fulham','I Love Fulham','www.ilovefulham.net'),
    ('Ipswich Town','Vital Ipswich','ipswich.vitalfootball.co.uk'),
    ('Leeds United','Vital Leeds','leeds.vitalfootball.co.uk'),
    ('Manchester City','Man City Square','mancitysquare.com'),
    ('Tottenham','Vital Spurs','spurs.vitalfootball.co.uk'),
    ('Tottenham','Hotspur HQ','hotspurhq.com'),
)
