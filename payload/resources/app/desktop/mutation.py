"""Disposable trials and pre-mission worlds for replaying a write exercise."""
from contextlib import contextmanager, closing
import sqlite3

from tools import engine


@contextmanager
def trial(db):
    db.execute('SAVEPOINT field_trial')
    try:
        yield
    finally:
        db.execute('ROLLBACK TO field_trial')
        db.execute('RELEASE field_trial')


def table_after(db, card, query):
    table = card['permission'].split(':')[1]
    with trial(db):
        columns, rows = engine.query_table(db, query, card['permission'])
        if columns:
            return columns, rows
        return engine.query_table(db, 'SELECT * FROM ' + table, 'read')


@contextmanager
def replay_world(db, profile, missions, card):
    with closing(sqlite3.connect(':memory:')) as scratch:
        row = db.execute('SELECT world FROM progress.before_mission WHERE mission=?',(card['id'],)).fetchone()
        if row:
            scratch.executescript(row[0])
        else:
            # Profiles created by the original terminal build have no snapshots.
            for name in ('world','seed'):
                scratch.executescript((engine.ROOT / 'sql' / (name+'.sql')).read_text(encoding='utf-8'))
            for prior in missions:
                if prior['id']==card['id']: break
                if prior['mode']=='data_change' and prior['id'] in engine.completed(db):
                    answer=prior.get('answer') or engine.data('answers')[prior['id']]
                    engine.run_sql(scratch,answer,prior['permission'])
        scratch.commit()
        scratch.execute('PRAGMA foreign_keys=ON')
        scratch.execute('ATTACH ? AS progress',(str(profile/'state.sqlite'),))
        yield scratch
