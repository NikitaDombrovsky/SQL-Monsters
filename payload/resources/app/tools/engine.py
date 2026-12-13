"""Локальный исполнитель заданий. Только стандартная библиотека Python."""
import json
import sqlite3
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def data(name):
    return json.loads((ROOT / "content" / (name + ".json")).read_text(encoding="utf-8"))

def tasks():
    return data("missions") + data("contracts")

def connect(folder):
    folder.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(folder / "world.sqlite")
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("ATTACH ? AS progress", (str(folder / "state.sqlite"),))
    if not db.execute("SELECT count(*) FROM main.sqlite_master").fetchone()[0]:
        db.executescript((ROOT / "sql/world.sql").read_text(encoding="utf-8"))
        db.executescript((ROOT / "sql/seed.sql").read_text(encoding="utf-8"))
    if not db.execute("SELECT count(*) FROM progress.sqlite_master").fetchone()[0]:
        state = sqlite3.connect(folder / "state.sqlite")
        state.executescript((ROOT / "sql/state.sql").read_text(encoding="utf-8"))
        state.close()
    return db

def completed(db):
    return {r[0] for r in db.execute("select id from progress.mission_progress")}

def query_table(db, sql, permission, parameters=()):
    ops = {sqlite3.SQLITE_INSERT:"insert", sqlite3.SQLITE_UPDATE:"update", sqlite3.SQLITE_DELETE:"delete"}
    def permit(action, a, b, schema, source):
        ok = (action == sqlite3.SQLITE_SELECT or
              (action == sqlite3.SQLITE_FUNCTION and b in {"count","sum","avg","min","max","like","round","coalesce","lower","upper","abs","length","total","ifnull"}) or
              ((schema == "main" or (schema is None and action == sqlite3.SQLITE_READ and b == "")) and a in {"species","regions","monsters","monster_catalog","observations","expeditions","expedition_team"} and
               (action == sqlite3.SQLITE_READ or permission == f"{ops.get(action)}:{a}")))
        return sqlite3.SQLITE_OK if ok else sqlite3.SQLITE_DENY
    db.set_authorizer(permit)
    ticks = iter(range(1000))
    db.set_progress_handler(lambda: int(next(ticks, None) is None), 1000)
    try:
        cur = db.execute(sql, parameters)
        rows = cur.fetchmany(5001)
        if len(rows)>5000:
            raise ValueError("Слишком много строк.")
        return [column[0] for column in cur.description or ()], rows
    finally:
        db.set_authorizer(None)
        db.set_progress_handler(None,0)

def run_sql(db, sql, permission):
    columns, rows = query_table(db, sql, permission)
    return len(columns), rows

def contract_fixture(db, key):
    # Shared temporary data for both preview and grading.
    if key=='C04':
        db.execute("UPDATE observations SET note=NULL WHERE id=102")
    elif key=='C07':
        db.execute('DELETE FROM expedition_team WHERE expedition_id=1 AND monster_id=3')
        db.execute('INSERT OR IGNORE INTO expedition_team VALUES(3,10)')
    elif key=='C10':
        db.execute('DELETE FROM expedition_team WHERE expedition_id=3 AND monster_id=10')

def outcome(db, sql, m):
    if m.get('id') in ('C04','C07','C10'):
        db.execute('SAVEPOINT roster')
        try:
            contract_fixture(db,m['id'])
            return evaluate(db,sql,m)
        finally:
            db.execute('ROLLBACK TO roster')
            db.execute('RELEASE roster')
    return evaluate(db,sql,m)

def evaluate(db, sql, m):
    width, rows = run_sql(db, sql, m["permission"])
    if m["mode"] == "data_change":
        table = m["permission"].split(":")[1]
        return Counter(db.execute(f'SELECT * FROM "{table}"'))
    return width, rows if m["mode"]=="ordered_result" else Counter(rows)

def battle(db, fighter, chapter, balance):
    hp,atk,defense,speed,element = db.execute("select health,attack,defense,speed,type from monster_catalog where id=?", (fighter,)).fetchone()
    atk += db.execute("select count(*) from progress.training_history where monster_id=?", (fighter,)).fetchone()[0]*balance["trainingAttack"]
    i=chapter-1
    cycle=balance["cycle"]
    enemy=balance.get('enemy',cycle[i])
    def hit(attack, armor, source, target):
        diff=(cycle.index(target)-cycle.index(source))%len(cycle)
        factor=balance["advantage"] if diff==1 else balance["disadvantage"] if diff==len(cycle)-1 else 1
        return max(1,math.floor(attack*factor-armor*balance["defenseFactor"]))
    turns=math.ceil(balance["bossHealth"][i]/hit(atk,balance["bossDefense"][i],element,enemy))
    incoming=turns-int(speed>=balance["bossSpeed"][i])
    return hp>incoming*hit(balance["bossAttack"][i],defense,enemy,element)

def attempt(db, mission, sql, *, replay=False):
    cards = data("reviews") if mission.startswith("R") else tasks()
    m=next(x for x in cards if x["id"]==mission)
    done=completed(db)
    if (mission in done) != replay or (not replay and m["requires"] and m["requires"] not in done):
        return False,"Задание недоступно."
    answer=m["answer"] if "answer" in m else data("answers")[mission]
    with db:
        db.execute("SAVEPOINT reference")
        try:
            expected=outcome(db,answer,m)
        finally:
            db.execute("ROLLBACK TO reference")
            db.execute("RELEASE reference")
        db.execute("SAVEPOINT candidate")
        try:
            safe_note=True
            if mission=='R05':
                # Test both a previous note and a second empty row without editing the save.
                db.execute('SAVEPOINT notes')
                try:
                    db.execute("UPDATE observations SET note='Уже заполнено' WHERE id=103")
                    db.execute("UPDATE observations SET note=NULL WHERE id=1")
                    before=Counter(db.execute('SELECT * FROM observations'))
                    safe_note=outcome(db,sql,m)==before
                finally:
                    db.execute('ROLLBACK TO notes')
                    db.execute('RELEASE notes')
            result=outcome(db,sql,m)
            ok=result==expected and safe_note
            msg="Проверь состав и порядок полей, строки и условия."
            if not safe_note:
                msg='Убедись, что проверил и номер, и отсутствие заметки. Уже заполненный текст нужно сохранить.'
            if m["mode"] != "data_change" and result[0] != expected[0]:
                msg = f"Проверь поля после SELECT. Столбцов в ответе: {result[0]}. Требуется: {expected[0]}."
            b=data("balance")
            if ok and m["boss"]:
                fighter=next(iter(result[1]))[0]
                if mission=='M09':
                    b['enemy']='Камень'
                ok=battle(db,fighter,m["chapter"],b)
                msg="Страж победил. Потренируй бойца и повтори."
            if ok and mission in ('M07','M08','M09','M18','M26','M27'):
                db.execute('SAVEPOINT variation')
                try:
                    if mission=='M07':
                        db.execute('UPDATE monsters SET health=40 WHERE id IN (1,2,3)')
                        db.execute('CREATE INDEX trial_health ON monsters(health, id DESC)')
                        msg='При одинаковом здоровье сначала нужен меньший номер. Добавь второе поле сортировки.'
                    elif mission=='M09':
                        db.execute('UPDATE species SET attack=100, speed=40+id WHERE id IN (1,2)')
                        msg='Если атака одинаковая, побеждает более быстрый питомец.'
                    elif mission=='M18':
                        db.execute('UPDATE monsters SET health=200 WHERE id=1')
                        db.execute('UPDATE monsters SET health=90 WHERE id=7')
                        msg='Самый крепкий питомец может быть из другого похода. Сначала отбери участников третьего.'
                    elif mission=='M08':
                        db.execute('UPDATE species SET speed=100 WHERE id IN (1,2,3)')
                        db.execute('UPDATE monsters SET health=health+id WHERE id IN (1,2,3)')
                        msg='При одинаковой скорости выше должен быть питомец с большим здоровьем.'
                    elif mission=='M26':
                        db.execute('DELETE FROM expedition_team WHERE expedition_id=1')
                        msg='Проверь, останется ли пустая экспедиция в отчёте с нулём участников.'
                    else:
                        db.execute('UPDATE monsters SET health=39 WHERE id=?',(fighter,))
                        db.execute('UPDATE monsters SET health=50 WHERE id IN (4,5,6)')
                        db.execute('DELETE FROM expedition_team WHERE monster_id=6')
                        msg='Проверь, как запрос выбирает бойца при изменении здоровья и состава отрядов.'
                    ok = outcome(db,sql,m) == outcome(db,answer,m)
                finally:
                    db.execute('ROLLBACK TO variation')
                    db.execute('RELEASE variation')
            if replay:
                db.execute("ROLLBACK TO candidate")
                db.execute("RELEASE candidate")
                return ok, "Поручение повторено." if ok else msg
            if ok:
                coins=b["bossCoins" if m["boss"] else "coins"]
                xp=b["bossXp" if m["boss"] else "xp"]
                db.execute("insert into progress.mission_progress(id) values(?)",(mission,))
                db.execute("insert into progress.reward_history values(?,?,?)",(mission,coins,xp))
                db.execute("update progress.player_state set coins=coins+?,xp=xp+?",(coins,xp))
                if m["egg"]:
                    db.execute("insert into progress.eggs(species_id,source) values(?,?)",(m["egg"],mission))
                msg=m["after"]
        except (sqlite3.Error,ValueError):
            ok,msg=False,"Проверь синтаксис, права задания и ограничения карточки."
        if not ok:
            db.execute("ROLLBACK TO candidate")
        db.execute("RELEASE candidate")
        if mission == 'M13' and not ok:
            msg += ' Правка отменена. Данные восстановлены. Исправь черновик.'
        db.execute("insert into progress.query_history(mission,sql_text,success) values(?,?,?)",(mission,sql,ok))
    return ok,msg

def hatch(db, species_id=None):
    """Hatch one selected egg, or all waiting eggs for the terminal client."""
    with db:
        eggs = db.execute(
            "SELECT species_id FROM progress.eggs WHERE hatched=0 "
            "AND (? IS NULL OR species_id=?) ORDER BY species_id", (species_id, species_id)
        ).fetchall()
        opened = []
        for (i,) in eggs:
            claimed = db.execute(
                "UPDATE progress.eggs SET hatched=1 WHERE species_id=? AND hatched=0", (i,)
            ).rowcount
            if claimed:
                db.execute("INSERT INTO monsters(species_id,nickname,health) SELECT id,name,health FROM species WHERE id=?", (i,))
                opened.append(i)
        return opened

def train(db,i):
    b=data("balance")
    with db:
        if not db.execute("select 1 from monsters where id=?",(i,)).fetchone():
            return False
        if not db.execute("update progress.player_state set coins=coins-? where coins>=?",(b["trainingCost"],b["trainingCost"])).rowcount:
            return False
        db.execute("insert into progress.training_history(monster_id) values(?)",(i,))
    return True
