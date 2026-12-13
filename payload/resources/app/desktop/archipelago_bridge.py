"""Desktop adapter for the expansion's independent save and rules."""
from contextlib import closing
import sqlite3

from expansions.archipelago import archipelago as game
from tools import engine


def unlocked(profile):
    with closing(game.readonly(profile/'state.sqlite')) as state:
        return bool(game.first(state,"SELECT count(*) FROM mission_progress WHERE id='M27'"))


def snapshot(db, practice):
    done={row[0] for row in db.execute('SELECT mission FROM archipelago_progress')}
    mission=next((card for card in game.CARDS if card['id'] not in done),None)
    offspring=[]
    for child,carrier,donor,ability,name,portrait in db.execute("""
        SELECT b.child_id,c.nickname,d.nickname,a.name,m.nickname,s.portrait
        FROM breeding_records b JOIN monsters c ON c.id=b.carrier_id
        JOIN monsters d ON d.id=b.donor_id JOIN abilities a ON a.id=b.inherited_id
        JOIN monsters m ON m.id=b.child_id JOIN species s ON s.id=m.species_id"""):
        gifts=[r[0] for r in db.execute('SELECT a.name FROM monster_abilities ma JOIN abilities a ON a.id=ma.ability_id WHERE ma.monster_id=? ORDER BY a.id',(child,))]
        offspring.append(dict(id=child,name=name,portrait=portrait,carrier=carrier,donor=donor,ability=ability,gifts=gifts))
    teams={}
    for expedition,mid,name,portrait in db.execute("""
        SELECT t.expedition_id,m.id,m.nickname,s.portrait FROM expedition_team t
        JOIN monsters m ON m.id=t.monster_id JOIN species s ON s.id=m.species_id
        WHERE t.expedition_id IN (28,36) ORDER BY t.expedition_id,m.id"""):
        teams.setdefault(expedition,[]).append(dict(id=mid,name=name,portrait=portrait))
    abilities = [dict(id=i, code=code, name=name, species=[], holders=[]) for i,code,name in
                 db.execute("SELECT id,code,name FROM abilities ORDER BY name")]
    by_id = {ability['id']:ability for ability in abilities}
    for aid,name in db.execute("""SELECT sa.ability_id,s.name FROM species_abilities sa
                                  JOIN species s ON s.id=sa.species_id ORDER BY s.name"""):
        by_id[aid]['species'].append(name)
    for aid,mid,name in db.execute("""SELECT ma.ability_id,m.id,m.nickname FROM monster_abilities ma
                                      JOIN monsters m ON m.id=ma.monster_id ORDER BY m.id"""):
        by_id[aid]['holders'].append(dict(id=mid,name=name))
    return dict(practice=practice,done=sorted(done),mission={k:v for k,v in mission.items() if k!='answer'} if mission else None,
                offspring=offspring,teams=teams,abilities=abilities,end=game.UI['done'])


def handle(profile,request):
    payload=request.get('sql') or {}
    practice=payload.get('practice') is True
    if not practice and not unlocked(profile):
        raise ValueError(game.UI['locked'])
    dest=profile/('archipelago-practice.sqlite' if practice else 'archipelago.sqlite')
    if not dest.exists():
        if request['action']!='islands_open':
            raise ValueError('Сначала открой карту архипелага.')
        source=engine.ROOT/'db/world.sqlite' if practice else profile/'world.sqlite'
        try:
            game.initialize(source,dest,rehearsal=practice)
        except FileExistsError:
            pass
    with closing(sqlite3.connect(dest.resolve().as_uri()+'?mode=rw',uri=True)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        state=snapshot(db,practice)
        if request['action']=='islands_open':return state
        mission=state['mission']
        if not mission or mission['id']!=request.get('mission'):
            raise ValueError('Это поручение уже закрыто. Открой маршрут снова.')
        sql=payload.get('query','')
        if not isinstance(sql,str) or not sql.strip() or len(sql)>16000:
            raise ValueError('Введи одну команду SELECT длиной до 16 000 знаков.')
        card=next(c for c in game.CARDS if c['id']==mission['id'])
        try:
            if request['action']=='islands_preview':
                columns,rows=game.query(db,sql,headers=True)
                return dict(columns=columns,rows=rows)
            columns,rows=game.query(db,sql,headers=True)
            ok=game.attempt(db,card,sql)
        except sqlite3.Error:
            raise ValueError('Запрос не выполнен. Проверь синтаксис и доступные таблицы главы.') from None
        return dict(snapshot(db,practice),accepted=ok,columns=columns,rows=rows,feedback=card['after'] if ok else game.UI['wrong'])
