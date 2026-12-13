from tools import engine


def residents(db):
    columns = ('id','name','species','type','health','attack','defense','speed','portrait','sessions')
    rows = db.execute("""
        SELECT m.id, m.nickname, s.name, s.type, m.health, s.attack, s.defense, s.speed, s.portrait,
               (SELECT COUNT(*) FROM progress.training_history t WHERE t.monster_id=m.id)
        FROM monsters m JOIN species s ON s.id=m.species_id ORDER BY m.id
    """)
    return [dict(zip(columns,row)) for row in rows]


def handle(db, action, selected):
    message = ''
    if action == 'hatch':
        if not engine.hatch(db,int(selected)):
            raise ValueError('Это яйцо уже открыто или ещё не получено.')
        message = 'Питомец вылупился и появился в реестре.'
    if action == 'train':
        if not engine.train(db,int(selected)):
            raise ValueError('Проверь запас монет и выбранного питомца.')
        message = 'Тренировка завершена. Боевая атака увеличилась.'
    eggs = db.execute("""
        SELECT s.id,s.name,e.source FROM progress.eggs e
        JOIN species s ON s.id=e.species_id WHERE e.hatched=0 ORDER BY s.id
    """)
    balance = engine.data('balance')
    return dict(pets=residents(db),eggs=[dict(id=i,name=n,source=m) for i,n,m in eggs],
                coins=db.execute('SELECT coins FROM progress.player_state').fetchone()[0],
                cost=balance['trainingCost'],gain=balance['trainingAttack'],message=message)
