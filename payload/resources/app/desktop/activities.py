"""Gameplay activities outside the graded mission history."""
from collections import Counter
from tools import engine


def flags(db):
    db.execute('CREATE TABLE IF NOT EXISTS progress.field_tools (name TEXT PRIMARY KEY, value TEXT NOT NULL)')
    return dict(db.execute('SELECT name,value FROM progress.field_tools'))


def remember(db, name, value='1'):
    with db:
        db.execute('INSERT OR REPLACE INTO progress.field_tools VALUES (?,?)', (name,value))


def catalogue(db, query):
    columns, rows = engine.query_table(db, query, 'read')
    fields, expected = engine.query_table(db, 'SELECT * FROM monster_catalog', 'read')
    return dict(columns=columns, rows=rows, correct=columns==fields and Counter(rows)==Counter(expected))


def activity(db, action, payload, done, saved):
    if action in ('catalogue','craft','use_tool'):
        if action!='catalogue' and 'M06' not in done:
            raise ValueError('Мастерская откроется после шестого поручения.')
        if action=='use_tool' and 'catalogue' not in saved:
            raise ValueError('Сначала создай улучшение.')
        result=catalogue(db,saved['catalogue'] if action=='use_tool' else payload)
        if result['correct']:
            if action=='craft': remember(db,'catalogue',payload)
            if action=='catalogue': remember(db,'seen_roster')
        return result
    if action=='rescue':
        if 'seen_roster' not in saved:
            raise ValueError('Сначала открой полный список бойцов.')
        ids=[int(n) for n in payload]
        fighters=list(db.execute('SELECT id, attack FROM monster_catalog WHERE nickname<>? ORDER BY attack DESC',('Росинка',)))
        eligible=dict(fighters)
        if len(set(ids))!=3 or any(n not in eligible for n in ids) or sorted((eligible[n] for n in ids),reverse=True)!=[p for _,p in fighters[:3]]:
            raise ValueError('Нужны три разных союзника с самыми высокими значениями attack.')
        remember(db,'rescued')
        return {'won':True}
    raise ValueError('Неизвестное действие.')
