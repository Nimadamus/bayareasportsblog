"""Update just the marked Sharks usage tables, leaving published data intact on feed errors."""
from datetime import datetime
from pathlib import Path
from html import escape
import json
import re
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

SEASON = 20262027
PAGE = Path(__file__).resolve().parents[1] / 'articles/sharks-2026-27-roster-depth-chart.html'
START, END = '<!-- sj-usage -->', '<!-- /sj-usage -->'


def fetch(path):
    req = Request('https://api-web.nhle.com/v1/' + path, headers={'User-Agent':'BayAreaSportsBlog/1.0'})
    with urlopen(req, timeout=12) as response:
        return json.load(response)


def clock(seconds):
    m, s = divmod(round(seconds), 60)
    return f'{m}:{s:02}'


def render(get, day):
    schedule = get(f'club-schedule-season/SJS/{SEASON}')
    games = sorted([g for g in schedule['games'] if g['gameType']==2 and
                    g['gameState'] in ('FINAL','OFF') and g['gameDate'] <= day], key=lambda g:g['gameDate'])
    last = games[-1]
    game = get(f"gamecenter/{last['id']}/boxscore")
    roster = get(f'roster/SJS/{SEASON}')
    stats = get(f'club-stats/SJS/{SEASON}/2')
    if (game['id'] != last['id'] or game['gameDate'] != last['gameDate'] or
            game['gameState'] not in ('FINAL','OFF') or game['season'] != SEASON or
            int(stats['season']) != SEASON or stats['gameType'] != 2):
        raise ValueError('NHL season or game mismatch')
    side, other = ('homeTeam','awayTeam') if game['homeTeam']['abbrev']=='SJS' else ('awayTeam','homeTeam')
    if game[side]['abbrev'] != 'SJS':
        raise ValueError('Unexpected team')
    box = game['playerByGameStats'][side]
    if len(box['forwards'])+len(box['defense']) < 16 or not box['goalies']:
        raise ValueError('Incomplete box score')
    shifts = {p['playerId']:p['toi'] for group in ('forwards','defense','goalies') for p in box[group]}
    total = {p['playerId']:p for group in ('skaters','goalies') for p in stats[group]}
    if sum(p['gamesStarted'] for p in stats['goalies']) != len(games):
        raise ValueError('Season stats and final scores have not synced yet')
    date = datetime.fromisoformat(last['gameDate']).strftime('%B %d, %Y').replace(' 0',' ')
    opp = escape(game[other]['abbrev'])
    result = f'{game[side]["score"]}–{game[other]["score"]}'
    out = [f'<div class="fan-stamp">Through {date} · <a href="https://www.nhl.com/gamecenter/{game["id"]}/boxscore">SJS {result} {opp} · box score</a></div>']
    ids = set()
    for key,label,minimum in [('forwards','Forwards',11),('defensemen','Defense',5),('goalies','Goaltenders',2)]:
        goalie = key == 'goalies'
        if len(roster[key]) < minimum:
            raise ValueError('Incomplete NHL roster')
        sort_key = 'gamesStarted' if goalie else 'avgTimeOnIcePerGame'
        players = sorted(roster[key],key=lambda p:-total.get(p['id'],{}).get(sort_key,0))
        heads = ['Player','GP','Starts','SV%','GAA','Last TOI'] if goalie else ['Player','GP','G','A','PTS','Avg TOI','Last TOI']
        rows = []
        for player in players:
            pid = int(player['id'])
            if pid in ids:
                raise ValueError('Duplicate player')
            ids.add(pid)
            name = escape(player['firstName']['default']+' '+player['lastName']['default'])
            number = escape(str(player.get('sweaterNumber') or '–'))
            pos = escape(player['positionCode'])
            identity = f'<a href="https://www.nhl.com/player/{pid}">{name}</a><small>#{number} · {pos}</small>'
            stat = total.get(pid)
            if not stat or not stat['gamesPlayed']:
                cells = ['—']*(len(heads)-2)
            elif goalie:
                cells = [stat['gamesPlayed'],stat['gamesStarted'],format(stat["savePercentage"],'.3f') if stat.get('savePercentage') is not None else '—',
                         format(stat['goalsAgainstAverage'],'.2f') if stat.get('goalsAgainstAverage') is not None else '—']
            else:
                cells = [stat['gamesPlayed'],stat['goals'],stat['assists'],stat['points'],clock(stat[sort_key])]
            cells.append(shifts.get(pid,'—'))
            rows.append('<tr><th scope="row">'+identity+'</th>'+''.join(f'<td>{escape(str(v))}</td>' for v in cells)+'</tr>')
        out.append(f'<h2 id="{key}">{label} <small>({len(players)})</small></h2>'
                   f'<div class="fan-scroll" role="region" tabindex="0" aria-label="{label} statistics"><table>'
                   '<thead><tr>'+''.join(f'<th scope="col">{h}</th>' for h in heads)+'</tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>')
    if len(ids.intersection(total)) < 17 or len(ids.intersection(shifts)) < 15:
        raise ValueError('Roster and results disagree')
    return '\n'.join(out)


def refresh(page=PAGE, get=fetch, day=None):
    day = day or datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat()
    src = page.read_bytes().decode()
    if src.count(START)!=1 or src.count(END)!=1:
        raise ValueError('Missing roster boundaries')
    before,rest = src.split(START)
    previous,after = rest.split(END)
    fresh = render(get,day)
    if previous == fresh:
        return
    new = before + START + fresh + END + after
    new = re.sub(r'"dateModified":"[^"]+"',f'"dateModified":"{day}"',new,count=1)
    tmp = page.with_suffix('.tmp')
    tmp.write_bytes(new.encode())
    tmp.replace(page)


if __name__ == '__main__':
    refresh()
