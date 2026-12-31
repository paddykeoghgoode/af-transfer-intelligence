"""Sections to audit for incremental reports before enabling them in league_desks."""
CANDIDATES = tuple(
    ('Sport Witness','https://sportwitness.co.uk/category/premier-league/'+slug+'/feed/',club)
    for slug,club in (
        ('bournemouth','Bournemouth'), ('brentford','Brentford'), ('brighton','Brighton'),
        ('crystal-palace','Crystal Palace'), ('everton','Everton'), ('fulham','Fulham'),
        ('leeds-united','Leeds United'), ('manchester-city','Manchester City'),
        ('newcastle-united','Newcastle United'), ('nottingham-forest','Nottingham Forest'),
        ('tottenham-hotspur','Tottenham'), ('west-ham-united','West Ham'),
    )
)
