"""Глава IV. Python 3.9+, SQLite, локальная копия мира."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sqlite3
import tempfile

ROOT = Path(__file__).resolve().parent


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


CARDS = [load(p) for p in sorted((ROOT / "missions/chapter_04").glob("M*.json"))]
UI = load("localization/ru.json")


def readonly(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)


def first(db, sql, args=()):
    return db.execute(sql, args).fetchone()[0]


def check(db):
    catalog = load("content/catalog.json")
    expected = [(s["id"], s["name"]) for s in catalog["species"]]
    if list(db.execute("SELECT id,name FROM species ORDER BY id")) != expected:
        raise ValueError("Каталог видов отличается от стартового.")
    db.execute("SELECT id,type FROM monster_catalog LIMIT 0")
    db.execute("SELECT id,species_id,nickname,health FROM monsters LIMIT 0")
    if list(db.execute("PRAGMA foreign_key_check")):
        raise ValueError("В исходном мире нарушены внешние ключи.")
    if first(db, "SELECT count(*) FROM regions WHERE id=4") or first(
        db, "SELECT count(*) FROM expeditions WHERE id IN (28,36)"
    ):
        raise ValueError("Идентификаторы архипелага уже заняты.")


def initialize(source, dest, rehearsal=False):
    if not rehearsal:
        with readonly(Path(source).with_name("state.sqlite")) as state:
            if not first(state, "SELECT count(*) FROM mission_progress WHERE id='M27'"):
                raise ValueError(UI["locked"])
    # Publish only a fully migrated copy. A second installer cannot replace it.
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staged = Path(tmp) / "chapter.sqlite"
        db = sqlite3.connect(staged)
        try:
            src = readonly(source)
            try:
                src.backup(db)
            finally:
                src.close()
            check(db)
            scripts = [(ROOT / p).read_text(encoding="utf-8") for p in
                       ("migrations/001.sql", "seeds/001.sql")]
            db.executescript("PRAGMA foreign_keys=ON; BEGIN;\n" + "\n".join(scripts))
            if list(db.execute("PRAGMA foreign_key_check")):
                raise ValueError("Ошибка внешнего ключа.")
            for idx, minimum in [(3, 3), (4, 1)]:
                if len(db.execute(CARDS[idx]["answer"]).fetchall()) < minimum:
                    raise ValueError("Исходный состав питомника не подходит для главы.")
            if not first(db, "SELECT count(*) FROM monster_abilities WHERE ability_id=2"):
                raise ValueError("В питомнике нужен хотя бы один водолаз.")
            db.commit()
        finally:
            db.close()
        os.link(staged, dest)


def query(db, sql, *, headers=False):
    allowed = {"abilities", "species_abilities", "monster_abilities", "breeding_records",
               "expedition_requirements", "species", "monsters", "monster_catalog",
               "expeditions", "expedition_team", "regions"}
    def permit(action, table, column, schema, source):
        ok = (action == sqlite3.SQLITE_SELECT or
              (action == sqlite3.SQLITE_READ and table in allowed) or
              (action == sqlite3.SQLITE_FUNCTION and column in
               {"count","sum","min","max","avg","coalesce","lower","upper","like"}))
        return sqlite3.SQLITE_OK if ok else sqlite3.SQLITE_DENY
    db.set_authorizer(permit)
    ticks = iter(range(1000))
    db.set_progress_handler(lambda: int(next(ticks, None) is None), 1000)
    try:
        cur = db.execute(sql)
        rows = cur.fetchmany(5001)
        if not cur.description or len(rows) > 5000:
            raise ValueError(UI["wrong"])
        return ([c[0] for c in cur.description] if headers else len(cur.description)), rows
    finally:
        db.set_authorizer(None)
        db.set_progress_handler(None, 0)


def team(db, mission, rows):
    ids = {x[0] for x in rows}
    if not ids or len(ids) != len(rows) or any(type(i) is not int for i in ids):
        return False
    members = {i: set() for i in ids}
    for monster, ability in db.execute("SELECT monster_id,ability_id FROM monster_abilities"):
        if monster in members:
            members[monster].add(ability)
    if not all(members.values()):
        return False
    eid = mission["expedition"]
    for ability, n in db.execute("SELECT ability_id,min_members FROM expedition_requirements WHERE expedition_id=?", (eid,)):
        if sum(ability in gifts for gifts in members.values()) < n:
            return False
    if eid == 28 and any(1 not in gifts for gifts in members.values()):
        return False
    if eid == 36 and not any(child in ids for child, in db.execute("SELECT child_id FROM breeding_records")):
        return False
    db.executemany("INSERT INTO expedition_team VALUES(?,?)", [(eid,i) for i in sorted(ids)])
    return True


def breed(db, row):
    carrier, donor, ability = row
    if any(type(x) is not int for x in row) or carrier == donor:
        return False
    parent = db.execute("""SELECT m.species_id,s.health FROM monsters m JOIN species s ON s.id=m.species_id
        WHERE m.id=? AND s.type='Огонь' AND EXISTS(
          SELECT 1 FROM monster_abilities ma JOIN abilities a ON a.id=ma.ability_id
          WHERE ma.monster_id=? AND ma.ability_id=? AND a.code='shade')
        AND NOT EXISTS(SELECT 1 FROM monster_abilities WHERE monster_id=m.id AND ability_id=?)""",
        (carrier,donor,ability,ability)).fetchone()
    if not parent:
        return False
    child = first(db, "SELECT max(id)+1 FROM monsters")
    name = f"Искра пролива {child}"
    while first(db, "SELECT count(*) FROM monsters WHERE nickname=?", (name,)):
        name += "·"
    db.execute("INSERT INTO monsters VALUES(?,?,?,?)", (child,parent[0],name,parent[1]))
    db.execute("INSERT INTO monster_abilities VALUES(?,?)", (child,ability))
    db.execute("INSERT INTO breeding_records VALUES(?,?,?,?)", (child,carrier,donor,ability))
    return True


def attempt(db, mission, sql):
    with db:
        db.execute("BEGIN IMMEDIATE")
        done = {r[0] for r in db.execute("SELECT mission FROM archipelago_progress")}
        if mission["id"] in done or mission["requires"] not in done | {"M27"}:
            return False
        width, rows = query(db, sql)
        if mission["mode"] == "team":
            ok = width == 1 and team(db, mission, rows)
        elif mission["mode"] == "breed":
            ok = width == 3 and len(rows) == 1 and breed(db, rows[0])
        else:
            columns, expected = query(db, mission["answer"])
            ok = width == columns and Counter(rows) == Counter(expected)
        if ok:
            db.execute("INSERT INTO archipelago_progress VALUES(?)", (mission["id"],))
        return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="отдельная база архипелага")
    parser.add_argument("--from-world", type=Path, help="создать из world.sqlite")
    parser.add_argument("--rehearsal", action="store_true", help="учебный вход до M27")
    args = parser.parse_args()
    if args.from_world:
        initialize(args.from_world, args.database, args.rehearsal)
    db = sqlite3.connect(args.database.resolve().as_uri()+"?mode=rw", uri=True)
    db.execute("PRAGMA foreign_keys=ON")
    for m in CARDS:
        if first(db, "SELECT count(*) FROM archipelago_progress WHERE mission=?", (m["id"],)):
            continue
        print(m["id"], m["title"], "\n"+m["brief"])
        while True:
            sql = input(UI["prompt"]+" > ").strip()
            if sql == "выход":
                return
            if sql == "?":
                print(m["hint"])
                continue
            try:
                if attempt(db,m,sql):
                    print(m["after"])
                    break
                print(UI["wrong"])
            except (ValueError, sqlite3.Error) as err:
                print(UI["wrong"], err)
    print(UI["done"])


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, ValueError) as err:
        raise SystemExit(str(err))
