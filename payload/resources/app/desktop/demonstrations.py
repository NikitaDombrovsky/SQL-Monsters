"""Small, disposable SQLite worlds. The client can select only predefined statements."""
from contextlib import closing
import sqlite3

SEED = """
CREATE TABLE monsters(id INTEGER PRIMARY KEY, nickname TEXT, health INTEGER);
INSERT INTO monsters VALUES (2,'Росинка',32),(5,'Уголёк',38),(7,'Лапник',42);
CREATE TABLE observations(id INTEGER PRIMARY KEY, region_id INTEGER, species_id INTEGER);
INSERT INTO observations VALUES (11,1,2),(12,2,2),(13,1,5),(14,2,7),(15,1,7);
CREATE TABLE expeditions(id INTEGER PRIMARY KEY, name TEXT);
INSERT INTO expeditions VALUES (1,'Причал'),(2,'Топь'),(3,'Перевал');
CREATE TABLE expedition_team(expedition_id INTEGER, monster_id INTEGER);
INSERT INTO expedition_team VALUES (1,5),(1,2),(2,7);
"""

# The result key always occupies the first column. Each source lists its matching field.
def cases(topic):
    if topic in ('M12','M13'):
        return [('monsters','id')], [
            ('Только Росинка', 'UPDATE monsters SET health = 45\nWHERE id = 2'),
            ('Без WHERE', 'UPDATE monsters SET health = 45')]
    if topic=='M16':
        return [('observations','id')], [
            ('Одна запись','DELETE FROM observations\nWHERE id = 13'),
            ('Весь район','DELETE FROM observations\nWHERE region_id = 1'),
            ('Весь журнал','DELETE FROM observations')]
    if topic=='M17':
        return [('expedition_team','monster_id'),('monsters','id')], [
            (label,'SELECT t.monster_id, m.nickname, t.expedition_id\nFROM expedition_team t\nJOIN monsters m ON m.id = t.monster_id'+suffix)
            for label,suffix in [('Все походы',''),('Только поход №1','\nWHERE t.expedition_id = 1')]]
    if topic=='M23':
        return None,[(label,f'SELECT {field}, COUNT(*)\nFROM observations\nGROUP BY {field}')
                     for label,field in [('По районам','region_id'),('По видам','species_id')]]
    if topic=='M26':
        return [('expeditions','id'),('expedition_team','expedition_id')], [
            (label,f'SELECT e.id, e.name, COUNT({field})\nFROM expeditions e\n{join} expedition_team t\nON e.id = t.expedition_id\nGROUP BY e.id')
            for label,join,field in [('JOIN','JOIN','t.monster_id'),('LEFT JOIN','LEFT JOIN','t.monster_id'),('COUNT(*)','LEFT JOIN','*')]]
    raise ValueError('Для этого урока нет демонстрации.')

def table(db, sql):
    cur=db.execute(sql)
    return dict(columns=[d[0] for d in cur.description],rows=cur.fetchall())

def show(topic, options):
    sources,variants=cases(topic)
    i=options.get('variant',0)
    if type(i)!=int or not 0<=i<len(variants):
        raise ValueError('Выбери вариант примера.')
    if topic=='M23':
        sources=[('observations',('region_id','species_id')[i])]
    sql=variants[i][1]
    with closing(sqlite3.connect(':memory:')) as db:
        db.executescript(SEED)
        inputs=[dict(name=name,field=field,**table(db,'SELECT * FROM '+name)) for name,field in sources]
        result=dict(choices=[v[0] for v in variants],sql=sql,inputs=inputs)
        if options.get('run') is not True:
            return result
        if sql.startswith(('UPDATE','DELETE')):
            db.execute(sql)
            after=table(db,'SELECT * FROM '+sources[0][0])
            result['changed']=[row[0] for row in inputs[0]['rows'] if row not in after['rows']]
        else:
            after=table(db,sql)
        result['output']=after
        return result
