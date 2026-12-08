import os
from flask import Flask, g
from flask_login import LoginManager

from app.config import Config
from app.models import db, User


def create_app(config_class=Config):
    """Создание и конфигурация приложения Flask."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Создаём папку для загруженных файлов если не существует
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Инициализация расширений
    db.init_app(app)
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'info'

    # Загрузчик пользователя для Flask-Login
    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    # Регистрация маршрутов
    from app.routes.auth import auth_bp
    from app.routes.main import main_bp
    from app.routes.complaints import complaints_bp
    from app.routes.admin import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(complaints_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')

    # Демо-аккаунты доступны в каждом запросе
    @app.context_processor
    def inject_demo_guests():
        from app.models import Notification, User
        from flask_login import current_user
        demo_guests = User.query.filter_by(role='user', is_demo=True).order_by(User.username).all()
        return {'Notification': Notification, 'demo_guests': demo_guests}

    # Создание таблиц БД
    with app.app_context():
        db.drop_all()  # Удаляем все таблицы
        db.create_all()  # Создаём заново с новыми полями
        _seed_data()

    return app


def _seed_data():
    """Заполнение БД начальными данными (категории, районы, демо-аккаунты, демо-жалобы)."""
    from datetime import datetime, timedelta
    from app.models import Category, District, Complaint, Notification

    # Категории если пустые
    if not Category.query.first():
        categories = [
            Category(name='Мусор и свалки', slug='trash', icon='bi-trash'),
            Category(name='Дороги и тротуары', slug='roads', icon='bi-signpost'),
            Category(name='Освещение', slug='lighting', icon='bi-lightbulb'),
            Category(name='Незаконная реклама', slug='advertising', icon='bi-megaphone'),
            Category(name='Состояние подъездов', slug='entrance', icon='bi-door-open'),
            Category(name='Нарушение торговли', slug='trade', icon='bi-cart'),
            Category(name='Бродячие животные', slug='animals', icon='bi-pet'),
        ]
        for cat in categories:
            db.session.add(cat)

    # Районы если пустые
    if not District.query.first():
        districts = [
            District(name='Центральный', center_lat=55.7558, center_lng=37.6173),
            District(name='Северный', center_lat=55.8000, center_lng=37.5500),
            District(name='Южный', center_lat=55.7000, center_lng=37.6500),
            District(name='Восточный', center_lat=55.7400, center_lng=37.7000),
            District(name='Западный', center_lat=55.7500, center_lng=37.5500),
        ]
        for dist in districts:
            db.session.add(dist)

    # Демо-аккаунты гостей — создаём всегда, если ещё не существуют
    demo_guests_data = [
        {'username': 'гость1', 'email': 'guest1@demo.ru', 'password': 'guest123'},
        {'username': 'гость2', 'email': 'guest2@demo.ru', 'password': 'guest123'},
        {'username': 'гость3', 'email': 'guest3@demo.ru', 'password': 'guest123'},
        {'username': 'гость4', 'email': 'guest4@demo.ru', 'password': 'guest123'},
        {'username': 'гость5', 'email': 'guest5@demo.ru', 'password': 'guest123'},
    ]
    for gdata in demo_guests_data:
        if not User.query.filter_by(username=gdata['username']).first():
            user = User(username=gdata['username'], email=gdata['email'], role='user', is_demo=True)
            user.set_password(gdata['password'])
            db.session.add(user)

    # Админ по умолчанию если нет админа
    if not User.query.filter_by(role='admin').first():
        admin = User(username='prhooor', email='a@gmail.com', role='admin')
        admin.set_password('12341234')
        db.session.add(admin)

    db.session.commit()

    # Демо-жалобы если нет жалоб
    if not Complaint.query.first():
        guests = User.query.filter_by(role='user').all()
        categories = Category.query.all()
        districts = District.query.all()

        demo_complaints = [
            {
                'title': 'Мусор во дворе',
                'description': 'На детской площадке накопился мусор, бутылки и пакеты. Дети играют в грязи. Просим организовать вывоз!',
                'category_slug': 'trash',
                'district_idx': 0,
                'status': 'in_progress',
                'lat': 55.7560,
                'lng': 37.6180,
            },
            {
                'title': 'Яма на дороге',
                'description': 'Глубокая яма на улице Ленина, 15. Машины разбивают подвеску, опасно для движения. Нужно срочно отремонтировать!',
                'category_slug': 'roads',
                'district_idx': 0,
                'status': 'pending',
                'lat': 55.7570,
                'lng': 37.6150,
            },
            {
                'title': 'Не работает фонарь',
                'description': 'На улице Пушкина, дом 10, не работает уличное освещение уже неделю. Тёмно и опасно проходить пешком.',
                'category_slug': 'lighting',
                'district_idx': 1,
                'status': 'in_progress',
                'lat': 55.8010,
                'lng': 37.5490,
            },
            {
                'title': 'Незаконный баннер',
                'description': 'На стене торгового центра повешен рекламный баннер без разрешения. Визуально загрязняет территорию.',
                'category_slug': 'advertising',
                'district_idx': 0,
                'status': 'resolved',
                'lat': 55.7540,
                'lng': 37.6200,
            },
            {
                'title': 'Разбитые ступеньки в подъезде',
                'description': 'В подъезде дома 22 по ул. Мира разбиты ступеньки, есть риск поскользнуться и упасть. Нужно отремонтировать.',
                'category_slug': 'entrance',
                'district_idx': 2,
                'status': 'pending',
                'lat': 55.6990,
                'lng': 37.6510,
            },
            {
                'title': 'Палатка с торговлей без лицензии',
                'description': 'У метро работает палатка с продажей товаров без лицензии и чеков. Нарушение правил торговли.',
                'category_slug': 'trade',
                'district_idx': 3,
                'status': 'in_progress',
                'lat': 55.7410,
                'lng': 37.7010,
            },
            {
                'title': 'Бродячая собака у школы',
                'description': 'У школы №15 постоянно бродит собака без ошейника. Родители боятся за детей, нужно обратиться в службу отлова.',
                'category_slug': 'animals',
                'district_idx': 4,
                'status': 'pending',
                'lat': 55.7510,
                'lng': 37.5490,
            },
            {
                'title': 'Снег не убран с крыши',
                'description': 'С крыши дома 5 по ул. Гагарина не убран снег и наледь. Опасность для прохожих. Нужно вызвать бригаду.',
                'category_slug': 'roads',
                'district_idx': 1,
                'status': 'resolved',
                'lat': 55.7990,
                'lng': 37.5510,
            },
            {
                'title': 'Протечка трубы в подъезде',
                'description': 'В подвале дома 8 по ул. Советской протечка трубы. Стены мокрые, возможен затопление.',
                'category_slug': 'entrance',
                'district_idx': 2,
                'status': 'resolved',
                'lat': 55.7010,
                'lng': 37.6490,
            },
            {
                'title': 'Сломанный светофор',
                'description': 'На перекрёстке улиц Центральная и Мира не работает светофор. Создаётся аварийная ситуация.',
                'category_slug': 'roads',
                'district_idx': 0,
                'status': 'pending',
                'lat': 55.7580,
                'lng': 37.6160,
            },
        ]

        for i, dc in enumerate(demo_complaints):
            user = guests[i % len(guests)]
            cat = next((c for c in categories if c.slug == dc['category_slug']), categories[0])
            dist = districts[dc['district_idx']]

            complaint = Complaint(
                title=dc['title'],
                description=dc['description'],
                category_id=cat.id,
                district_id=dist.id,
                user_id=user.id,
                latitude=dc['lat'],
                longitude=dc['lng'],
                status=dc['status'],
                created_at=datetime.utcnow() - timedelta(days=10 - i, hours=i % 24),
                updated_at=datetime.utcnow() - timedelta(days=5 - i, hours=i % 24),
            )
            db.session.add(complaint)

            # Уведомления для админов о новых жалобах
            admins = User.query.filter_by(role='admin').all()
            for admin in admins:
                notif = Notification(
                    user_id=admin.id,
                    complaint_id=complaint.id,
                    message=f'Новая жалоба "{complaint.title}" от {user.username}',
                    is_read=False
                )
                db.session.add(notif)

        db.session.commit()
