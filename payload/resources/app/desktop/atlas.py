"""Profile-owned SQLite tools for the species field guide."""
from collections import Counter
import sqlite3

from desktop import activities
from tools import engine


RULES = {
    'search': 'SELECT id FROM species WHERE lower(name) LIKE :value',
    'element': 'SELECT id FROM species WHERE type = :value'
}


def matching(db, query, value):
    fields, rows = engine.query_table(db, query, 'read', {'value': value})
    if len(fields)!=1 or any(type(row[0]) is not int for row in rows):
        raise ValueError('Верни один столбец с номерами видов.')
    return [row[0] for row in rows]


def handle(db, request, saved):
    # This worker serves one request; use Unicode lowercase for Cyrillic names.
    db.create_function('lower',1,lambda text: None if text is None else str(text).lower())
    action=request['action']
    data=request.get('sql') or {}
    fields, rows=engine.query_table(db,'SELECT * FROM species ORDER BY id','read')
    cards=[dict(zip(fields,row)) for row in rows]
    types=sorted({card['type'] for card in cards})
    if action=='atlas_craft':
        kind=request.get('mission')
        if kind not in RULES:
            raise ValueError('Неизвестный инструмент атласа.')
        query=data.get('query','')
        if not query.strip() or len(query)>16000:
            raise ValueError('Введи одну команду SELECT.')
        trials=types+['Нет такой стихии'] if kind=='element' else [
            '%'+str(card['name']).lower()[:2]+'%' for card in cards
        ]+['%'+cards[0]['name'].lower()[1:4]+'%', '%нет такого вида%']
        try:
            for value in dict.fromkeys(trials):
                if Counter(matching(db,query,value))!=Counter(matching(db,RULES[kind],value)):
                    raise ValueError('Проверка нашла пропущенные или лишние виды. Используй параметр :value.')
        except sqlite3.Error:
            raise ValueError('Проверь SQL: нужны номера видов из species и параметр :value.') from None
        activities.remember(db,'atlas_'+kind,query)
        saved['atlas_'+kind]=query
    selected={card['id'] for card in cards}
    for kind in RULES:
        value=data.get(kind,'').strip()
        if not value: continue
        query=saved.get('atlas_'+kind)
        if not query: raise ValueError('Сначала создай этот инструмент.')
        if kind=='search': value='%'+value.lower()+'%'
        selected.intersection_update(matching(db,query,value))
    return dict(cards=[c for c in cards if c['id'] in selected],types=types,
                tools=[kind for kind in RULES if 'atlas_'+kind in saved])
