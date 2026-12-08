from app import create_app
from app.models import User

app = create_app()
with app.app_context():
    print('Демо-аккаунтов (is_demo=True):', User.query.filter_by(is_demo=True).count())
    print('Всего пользователей:', User.query.count())
    for u in User.query.filter_by(is_demo=True).all():
        print('  OK', u.username, '| is_demo:', u.is_demo)
