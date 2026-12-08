from app import create_app
from app.models import User

app = create_app()
with app.app_context():
    # Обновляем существующих демо-пользователей
    demo_users = User.query.filter_by(role='user').all()
    for u in demo_users:
        if u.username.startswith('гость'):
            u.is_demo = True
    
    # Сохраняем
    from app import db
    db.session.commit()
    
    print('Обновлено демо-аккаунтов:', User.query.filter_by(is_demo=True).count())
    print('Обычных пользователей:', User.query.filter_by(is_demo=False).count())
