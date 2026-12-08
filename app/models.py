from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    """Модель пользователя."""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), default='user')  # user / admin
    is_demo = db.Column(db.Boolean, default=False)  # демо-аккаунт
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Связи
    complaints = db.relationship('Complaint', backref='author', lazy='dynamic',
                                 foreign_keys='Complaint.user_id')
    assigned_complaints = db.relationship('Complaint', backref='assignee', lazy='dynamic',
                                          foreign_keys='Complaint.assigned_to')
    notifications = db.relationship('Notification', backref='user', lazy='dynamic')

    def set_password(self, password):
        """Хэширование пароля."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Проверка пароля."""
        return check_password_hash(self.password_hash, password)

    def unread_notifications_count(self):
        """Количество непрочитанных уведомлений."""
        return Notification.query.filter_by(user_id=self.id, is_read=False).count()

    def __repr__(self):
        return f'<User {self.username}>'


class Category(db.Model):
    """Категория жалобы."""
    __tablename__ = 'categories'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    slug = db.Column(db.String(50), unique=True, nullable=False)
    icon = db.Column(db.String(20), default='bi-question-circle')

    complaints = db.relationship('Complaint', backref='category', lazy='dynamic')

    def __repr__(self):
        return f'<Category {self.name}>'


class District(db.Model):
    """Район города."""
    __tablename__ = 'districts'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    center_lat = db.Column(db.Float, default=55.7558)
    center_lng = db.Column(db.Float, default=37.6173)

    complaints = db.relationship('Complaint', backref='district', lazy='dynamic')

    def __repr__(self):
        return f'<District {self.name}>'


class Complaint(db.Model):
    """Заявка (жалоба) жителя."""
    __tablename__ = 'complaints'

    STATUS_CHOICES = [
        ('pending', 'Ожидает'),
        ('in_progress', 'В работе'),
        ('resolved', 'Решено')
    ]

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    photo = db.Column(db.String(255), default=None)
    status = db.Column(db.String(20), default='pending', index=True)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)

    # Foreign keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=False)
    district_id = db.Column(db.Integer, db.ForeignKey('districts.id'), nullable=False)
    assigned_to = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    notifications = db.relationship('Notification', backref='complaint', lazy='dynamic')
    ratings = db.relationship('ComplaintRating', backref='complaint', lazy='dynamic',
                              cascade='all, delete-orphan')

    def get_likes(self):
        """Получить количество лайков."""
        return ComplaintRating.query.filter_by(
            complaint_id=self.id, is_like=True
        ).count()

    def get_dislikes(self):
        """Получить количество дизлайков."""
        return ComplaintRating.query.filter_by(
            complaint_id=self.id, is_like=False
        ).count()

    def get_total_votes(self):
        """Получить общее количество голосов."""
        return ComplaintRating.query.filter_by(
            complaint_id=self.id
        ).count()

    def get_score(self):
        """Получить общий счёт (лайки минус дизлайки)."""
        return self.get_likes() - self.get_dislikes()

    def get_max_score(self):
        """Получить максимальный возможный счёт."""
        total = self.get_total_votes()
        return total

    def get_score_percentage(self):
        """Получить процент от шкалы (-100 до 100)."""
        total = self.get_total_votes()
        if total == 0:
            return 0
        score = self.get_score()
        return round((score / total) * 100, 1)

    def has_voted(self, user_id):
        """Проверить, голосовал ли пользователь."""
        return ComplaintRating.query.filter_by(
            complaint_id=self.id, user_id=user_id
        ).first() is not None

    def get_user_vote(self, user_id):
        """Получить голос пользователя (True=лайк, False=дизлайк, None=нет голоса)."""
        vote = ComplaintRating.query.filter_by(
            complaint_id=self.id, user_id=user_id
        ).first()
        return vote.is_like if vote else None

    def get_status_display(self):
        """Получить отображаемое название статуса."""
        for code, label in self.STATUS_CHOICES:
            if code == self.status:
                return label
        return self.status

    def __repr__(self):
        return f'<Complaint {self.title}>'


class ComplaintRating(db.Model):
    """Голос за/против жалобы."""
    __tablename__ = 'complaint_ratings'

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(db.Integer, db.ForeignKey('complaints.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    is_like = db.Column(db.Boolean, nullable=False)  # True = лайк, False = дизлайк
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Ограничение: один пользователь может проголосовать только один раз
    __table_args__ = (
        db.UniqueConstraint('complaint_id', 'user_id', name='unique_complaint_user_vote'),
    )

    def __repr__(self):
        return f'<ComplaintRating {"like" if self.is_like else "dislike"} for complaint {self.complaint_id}>'


class Notification(db.Model):
    """Уведомление для пользователя."""
    __tablename__ = 'notifications'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    complaint_id = db.Column(db.Integer, db.ForeignKey('complaints.id'), nullable=True)
    message = db.Column(db.String(300), nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Notification {self.message[:30]}>'
