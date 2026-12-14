"""One local request per process; the Electron main process serializes calls."""
from collections import Counter
import random
import sqlite3
import json
import re
import sys
from pathlib import Path
from contextlib import closing, ExitStack

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import engine
from desktop import activities, atlas, contracts, mutation, nursery


def handle(folder, request):
    if request['action']=='demonstrate':
        from desktop.demonstrations import show
        return show(request.get('mission'), request.get('sql') or {})
    if request['action'] == 'profiles':
        entries = folder.iterdir() if folder.exists() else []
        names = [entry.name for entry in entries if not entry.is_symlink()
                 and (entry / 'state.sqlite').is_file() and (entry / 'world.sqlite').is_file()]
        return {'profiles': sorted(names, key=str.casefold)}
    profile = request['profile'].strip()
    if not re.fullmatch(r'[а-яА-ЯёЁa-zA-Z0-9_-]{1,32}', profile):
        raise ValueError(engine.data('ru')['badProfile'])
    if request['action'] in ('islands_open','islands_preview','islands_submit'):
        from desktop import archipelago_bridge
        return archipelago_bridge.handle(folder/profile,request)
    if request['action'] == 'create':
        folder.mkdir(parents=True, exist_ok=True)
        try:
            (folder / profile).mkdir()
        except FileExistsError:
            raise ValueError('Такой профиль уже есть. Выбери его в списке или придумай другое имя.')
        request = dict(request, action='open')
    with closing(engine.connect(folder / profile)) as db, ExitStack() as stack:
        db.execute("CREATE TABLE IF NOT EXISTS progress.before_mission(mission TEXT PRIMARY KEY,world TEXT NOT NULL)")
        if request['action'] in ('contracts','contract_preview','contract_submit'):
            return contracts.handle(db,request)
        if request['action'] in ('nursery','hatch','train'):
            return nursery.handle(db,request['action'],request.get('sql'))
        saved = activities.flags(db)
        if request['action'] in ('atlas','atlas_craft'):
            return atlas.handle(db,request,saved)
        done = engine.completed(db)
        if request['action'] in ('catalogue','craft','use_tool','rescue'):
            return activities.activity(db,request['action'],request.get('sql'),done,saved)
        cards = engine.data('missions') + engine.data('reviews')
        missions = [m for chapter in (1,2,3) for m in cards if m['chapter']==chapter]
        if request['action']=='route':
            next_id=next((m['id'] for m in missions if m['id'] not in done), None)
            scout='M08' in done and 'M09' not in done and 'scouted_limit' not in saved
            stops=[]
            for index, card in enumerate(missions):
                key=card['id']
                previous=missions[index-1] if index else None
                status='done' if key in done else 'current' if key==next_id else 'locked'
                condition=''
                if scout and key=='M09':
                    status,condition='locked','После разведки у лодок'
                elif status=='locked' and previous:
                    condition=f"После {previous['id']} «{previous['title']}»"
                stops.append(dict(id=key,chapter=card['chapter'],title=card['title'],
                                  status=status,condition=condition,boss=card['boss']))
            return dict(stops=stops,scout=scout,islandsUnlocked="M27" in done)
        current = next((m for m in missions if m['id'] not in engine.completed(db)), None)
        replay = bool(request.get('replay'))
        if replay:
            current = next((m for m in missions if m['id']==request.get('mission') and m['id'] in engine.completed(db)), None)
            if not current:
                raise ValueError('Повторять можно завершённые поручения.')
        if request['action']=='encounter':
            current=next((m for m in missions if m['id']==request.get('mission') and m['id'] in engine.completed(db)),None)
            if not current: raise ValueError('Разведка пока недоступна.')
        pending_scout = 'M08' in done and 'M09' not in done and 'scouted_limit' not in saved and not replay
        if pending_scout and request['action'] in ('open','exercise'):
            current=next(m for m in missions if m['id']=='M08')
        passed = pending_scout and request['action']=='open'
        message = ''
        rows = None
        columns = []
        reward = None
        action = request['action']
        lesson = engine.data('lessons').get(current['id'], {}) if current else {}
        review = bool(current and current['id'].startswith('R'))
        if review:
            lesson = {'dialogue': {'hint':current['hint']}}
            current = {key:value for key,value in current.items() if key != 'answer'}
        # Short practices are saved separately from mission rewards and never block replay.
        key = current['id'] if current else ''
        checkpoint = lesson.get('checkpoint')
        flag = 'practice_'+key
        pending = (checkpoint and not replay and flag not in saved
                   and (pending_scout if key=='M08' else key not in done)
                   and (key!='M17' or 'cleaned' in saved))
        sample=None
        if pending:
            if key=='M17':
                sample=dict(columns=['id','nickname'],rows=list(db.execute('SELECT id,nickname FROM monsters WHERE id BETWEEN 6 AND 8 ORDER BY nickname')))
            elif key=='M18':
                sample=dict(columns=['expedition_id','monster_id'],rows=list(db.execute('SELECT * FROM expedition_team ORDER BY expedition_id,monster_id')))
            if action=='exercise' and request.get('mission')==key:
                query=request.get('sql','')
                if not isinstance(query,str) or not query.strip() or len(query)>16000:
                    raise ValueError('Введи один запрос SELECT.')
                expected=checkpoint['exercise']['answer']
                try:
                    columns,rows=engine.query_table(db,query,'read')
                    width,reference=engine.run_sql(db,expected,'read')
                except (sqlite3.Error,ValueError):
                    return dict(feedback='Проверь порядок команд и имена полей. '+checkpoint['caption'])
                ok=len(columns)==width and Counter(rows)==Counter(reference)
                if ok:
                    activities.remember(db,flag)
                return dict(ready=ok,feedback='Получилось!' if ok else checkpoint['caption'],columns=columns,rows=rows)
            if action!='open':
                raise ValueError('Сначала выполни короткую практику.')
            lesson=dict(checkpoint,dialogue={},exercise={'starter':checkpoint['exercise']['starter']})
        if pending_scout and request['action'] in ('submit','preview','exercise'):
            raise ValueError('Сначала пройди разведку у лодок.')
        if action == 'encounter':
            target = lesson.get('encounter')
            if not target or current['id'] != request.get('mission') or current['id'] not in engine.completed(db):
                raise ValueError('Разведка пока недоступна.')
            fields, selected = engine.query_table(db, request['sql'], 'read')
            if fields!=['id'] or len(selected)!=1:
                raise ValueError('Верни один столбец id и одну строку для выбранного разведчика.')
            fighter = selected[0][0]
            if not db.execute('select 1 from monsters where id=?',(fighter,)).fetchone():
                raise ValueError('Выбери питомца.')
            if 'M08' not in done:
                raise ValueError('Сначала помоги с посадкой в лодку.')
            query=request['sql']
            plan=db.execute("SELECT id FROM monster_catalog WHERE type='Камень' ORDER BY attack DESC,id LIMIT 1").fetchone()
            if selected[0]!=plan or not re.search(r'\border\s+by\b',query,re.I) or not re.search(r'\blimit\b',query,re.I):
                raise ValueError('Отбери каменных питомцев, отсортируй по атаке и оставь одного через LIMIT.')
            balance = engine.data('balance')
            index = balance['cycle'].index(target['type'])
            for stat in ('Health','Attack','Defense','Speed'):
                balance['boss'+stat][index] = target[stat.lower()]
            won=engine.battle(db,fighter,index+1,balance)
            if won: activities.remember(db,'scouted_limit')
            return {'won':won,'fighter':fighter}
        starter = {'M01':'','M05':'SELECT * FROM monster_catalog'}.get(current['id'] if current else '', 'SELECT * FROM monsters')
        if action == 'open' and lesson.get('starterFrom'):
            previous = db.execute(
                'SELECT sql_text FROM progress.query_history WHERE mission=? AND success=1 ORDER BY id DESC LIMIT 1',
                (lesson['starterFrom'],)
            ).fetchone()
            if previous:
                starter = previous[0]
        writing = current and current['mode']=='data_change'
        if writing:
            starter = 'SELECT * FROM ' + current['permission'].split(':')[1]
        drafts = {
            'M04':'SELECT nickname, health FROM monsters WHERE health > 40',
            'M06':"SELECT nickname, type FROM monster_catalog WHERE type='Вода' AND type='Лес'",
            'M08':'SELECT id, nickname, speed FROM monster_catalog ORDER BY speed ASC, health ASC LIMIT 2',
            'M13':'UPDATE monsters SET health = 45',
            'M26':'SELECT e.name, COUNT(*) FROM expeditions e JOIN expedition_team t ON t.expedition_id=e.id GROUP BY e.id',
        }
        if current:
            starter = drafts.get(current['id'], starter)
            if current['boss'] or review:
                starter = ''
        bridge = bool(current and current['id']=='M17' and not replay and 'cleaned' not in saved)
        if bridge:
            lesson = dict(title='Практика после M16 · Ложный след',body='В учебной копии журнала запись №101 признали ошибочной. Удали только её. Настоящий журнал останется цел.',caption='Напиши запрос с DELETE и условием отбора.',exercise={'starter':'DELETE FROM observations '},dialogue={})
            if action=='exercise':
                card = dict(permission='delete:observations',mode='data_change')
                query=request.get('sql','')
                with mutation.trial(db):
                    expected=engine.outcome(db,'DELETE FROM observations WHERE id=101',card)
                with mutation.trial(db):
                    actual=engine.outcome(db,query,card)
                if expected==actual:
                    activities.remember(db,'cleaned')
                    return dict(feedback='Получилось!',ready=True)
                return dict(feedback='Проверь номер и условие. Копия восстановлена.')
            if action!='open':
                raise ValueError('Заверши практику перед походом.')
        world=db
        if replay and writing:
            world=stack.enter_context(mutation.replay_world(db,folder/profile,missions,current))
        if action == 'reference':
            table = request.get('sql')
            if not current or request.get('mission') != current['id'] or table not in ('observations','expedition_team','species','regions','expeditions'):
                raise ValueError('Таблица недоступна.')
            columns, rows = engine.query_table(world, 'SELECT * FROM '+table, 'read')
            return dict(columns=columns, rows=rows)
        if action in ('preview', 'submit', 'exercise'):
            if not current or request.get('mission') != current['id']:
                raise ValueError('Открой следующее поручение.')
            query = request.get('sql', '')
            if not query.strip() or len(query) > 16000:
                raise ValueError('Введи одну команду SQL до 16 000 знаков.')
            if action == 'exercise':
                try:
                    if writing:
                        with mutation.trial(world):
                            actual=engine.outcome(world,query,current)
                        with mutation.trial(world):
                            expected=engine.outcome(world,lesson['exercise']['answer'],current)
                        columns,rows=mutation.table_after(world,current,query)
                        return dict(feedback='Получилось!' if actual==expected else 'Проверь изменение в таблице.',columns=columns,rows=rows)
                    columns, rows = engine.query_table(world, query, 'read')
                except (sqlite3.Error, ValueError):
                    return {'feedback': 'Запрос не выполнился. Проверь слова SQL и имена полей.', 'rows': []}
                expected_width, expected = engine.run_sql(db, lesson['exercise']['answer'], 'read')
                correct = len(columns) == expected_width and (rows == expected if current['id'] in ('M07','M08','M09','M27') else Counter(rows) == Counter(expected))
                return {'feedback': 'Получилось!' if correct else 'Посмотри ещё раз, какие столбцы и строки нужны.', 'rows': rows, 'columns': columns}
            if action == 'preview':
                if current['id']=='M26':
                    with mutation.trial(db):
                        db.execute('DELETE FROM expedition_team WHERE expedition_id=1')
                        columns,rows=engine.query_table(db,query,'read')
                    message='Проба на копии. В походе №1 нет участников. Он должен остаться в отчёте с нулём.'
                else:
                    columns, rows = mutation.table_after(world,current,query) if writing else engine.query_table(world, query, 'read')
            else:
                if writing and not replay:
                    with db:
                        db.execute('INSERT OR IGNORE INTO progress.before_mission VALUES (?,?)',
                                   (current['id'],'\n'.join(db.iterdump())))
                ok, message = engine.attempt(world, current['id'], query, replay=replay)
                passed = ok
                if ok and not replay:
                    coins, xp = db.execute('select coins,xp from progress.reward_history where mission=?',(current['id'],)).fetchone()
                    reward = dict(coins=coins, xp=xp, egg=bool(current['egg']))
        elif action != 'open':
            raise ValueError('Неизвестная команда.')
        coins, xp = db.execute('select coins,xp from progress.player_state').fetchone()
        hint_ready = bool(current and db.execute(
            "SELECT 1 FROM progress.query_history WHERE mission=? AND success=0 LIMIT 1",
            (current["id"],)
        ).fetchone())
        done=engine.completed(db)
        lessons=engine.data('lessons')
        journal=[dict(chapter=m['chapter'],id=m['id'],title=m['title'],topic=lessons.get(m['id'],{}).get('title',m['title']),
                      notes=lessons.get(m['id'],{}).get('journal',m['brief'])) for m in missions if m['id'] in done]
        fighters=[dict(zip(('id','name','type','attack','portrait'),row)) for row in db.execute('select m.id,m.nickname,s.type,s.attack,s.portrait from monsters m join species s on s.id=m.species_id order by m.id')]
        return dict(sample=sample,checkpoint=bool(pending),bridge=bridge,rescueNeeded=not done and 'rescued' not in saved, scoutPending=pending_scout,
                    workshop=bool(current and not review and not bridge and not current['boss'] and 'M06' in done), crafted='catalogue' in saved,
                    fact=random.choice(engine.data('facts')) if passed and current['id'] in ('M02','M05','M08') else '',
                    replay=replay, journal=journal, fighters=fighters,
                    completedChapters=[c for c in (1,2,3) if all(m['id'] in done for m in missions if m['chapter']==c)],review=review, columns=columns, hintReady=hint_ready, mission=current, passed=passed,
                    newTasks=[card['title'] for card in engine.data('contracts') if card['requires']==current['id']] if reward else [],
                    lesson=lesson, reward=reward, starter=starter, message=message, rows=rows, coins=coins, xp=xp)


if __name__ == '__main__':
    try:
        result = handle(Path(sys.argv[1]), json.load(sys.stdin))
    except ValueError as exc:
        result = {'error':str(exc)}
    except Exception:
        result = {'error':'Не удалось выполнить операцию. Проверь запрос и доступность файлов профиля.'}
    print(json.dumps(result, ensure_ascii=True))
