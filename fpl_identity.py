"""AF-07.03. Mirror of the FPL identity contract in both data producers."""


def identity_index(boot, season):
    """Use provider IDs for joins and independent codes for collision checks."""
    events = boot.get('events') or []
    if not events or not events[0]['deadline_time'].startswith(season[:4] + '-'):
        raise ValueError('Unexpected FPL season')

    def index(rows):
        result, codes = {}, set()
        for row in rows:
            key, code = row['id'], row['code']
            if (type(key) is not int or key <= 0 or key in result
                    or type(code) is not int or code <= 0 or code in codes):
                raise ValueError('Invalid or duplicate FPL identity')
            result[key] = code
            codes.add(code)
        if not result:
            raise ValueError('Empty FPL roster')
        return result

    clubs = index(boot['teams'])
    eligible = [p for p in boot['elements'] if not p.get('has_temporary_code')]
    players = index(eligible)
    result = {}
    for player in eligible:
        pid, team = player['id'], player['team']
        if type(team) is not int or team not in clubs:
            raise ValueError('Unknown FPL club')
        result[pid] = dict(player_id=f'fpl:{season}:{pid}', player_code=players[pid],
                           club_id=f'fpl:{season}:team:{team}', club_code=clubs[team])
    return result
