"""Optional requests on the noticeboard share the campaign reward ledger."""
from tools import engine


def handle(db, request):
    cards = engine.data('contracts')
    done = engine.completed(db)
    board = [dict(card, unlocked=card['requires'] in done or card['id'] in done, completed=card['id'] in done)
             for card in cards]
    if request['action']=='contracts':
        return {'cards':board}
    card = next((card for card in board if card['id']==request.get('mission')), None)
    if not card or not card['unlocked']:
        raise ValueError('Сначала выполни сюжетное поручение, указанное на доске.')
    query = request.get('sql','')
    if not isinstance(query,str) or not query.strip() or len(query)>16000:
        raise ValueError('Введи одну команду SQL до 16 000 знаков.')
    if request['action']=='contract_preview':
        if card['id'] in ('C04','C07','C10'):
            from desktop import mutation
            with mutation.trial(db):
                engine.contract_fixture(db,card['id'])
                if card['permission']=='read':
                    columns,rows=engine.query_table(db,query,'read')
                    return dict(columns=columns,rows=rows)
                columns, rows = mutation.table_after(db,card,query)
                return dict(columns=columns,rows=rows)
        columns,rows = engine.query_table(db,query,'read')
        return dict(columns=columns,rows=rows)
    replay = bool(request.get('replay'))
    ok,message = engine.attempt(db,card['id'],query,replay=replay)
    coins,xp = db.execute('SELECT coins,xp FROM progress.player_state').fetchone()
    reward = None
    if ok and not replay:
        earned,experience = db.execute(
            'SELECT coins,xp FROM progress.reward_history WHERE mission=?',(card['id'],)
        ).fetchone()
        reward = dict(coins=earned,xp=experience)
    return dict(ok=ok,message=message,reward=reward,coins=coins,xp=xp)
