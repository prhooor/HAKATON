from flask import Blueprint, render_template, request, url_for, flash, redirect
from flask_login import login_user, current_user, logout_user
from sqlalchemy import func

from app import db
from app.models import Complaint, Category, District, User

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    """Главная страница с обзором статистики."""
    from app import db

    # Общая статистика
    total_complaints = Complaint.query.count()
    pending = Complaint.query.filter_by(status='pending').count()
    in_progress = Complaint.query.filter_by(status='in_progress').count()
    resolved = Complaint.query.filter_by(status='resolved').count()
    total_users = User.query.count()

    # Горячие точки — топ-5 районов по количеству жалоб
    hot_districts = db.session.query(
        District.name, func.count(Complaint.id).label('count')
    ).join(Complaint, District.id == Complaint.district_id) \
     .group_by(District.id) \
     .order_by(func.count(Complaint.id).desc()) \
     .limit(5).all()

    # Последние жалобы
    recent_complaints = Complaint.query.order_by(Complaint.created_at.desc()).limit(8).all()

    # Статистика по категориям
    category_stats = db.session.query(
        Category.name, func.count(Complaint.id).label('count')
    ).join(Complaint, Category.id == Complaint.category_id) \
     .group_by(Category.id) \
     .order_by(func.count(Complaint.id).desc()) \
     .all()

    return render_template(
        'index.html',
        stats={
            'total': total_complaints,
            'pending': pending,
            'in_progress': in_progress,
            'resolved': resolved,
            'users': total_users
        },
        hot_districts=hot_districts,
        recent_complaints=recent_complaints,
        category_stats=category_stats,
        title='Главная'
    )


@main_bp.route('/map')
def map_page():
    """Страница с интерактивной картой жалоб."""
    from app.models import Category
    categories = Category.query.order_by(Category.name).all()
    return render_template('map.html', title='Карта жалоб', categories=categories)


@main_bp.route('/demo-accounts')
def demo_accounts():
    """Страница с демо-аккаунтами для тестирования."""
    guests = User.query.filter_by(role='user', is_demo=True).order_by(User.username).all()
    return render_template('demo_accounts.html', guests=guests, title='Демо-аккаунты')


@main_bp.route('/demo-login/<username>')
def demo_login(username):
    """Быстрый вход в демо-аккаунт без пароля."""
    user = User.query.filter_by(username=username).first()
    if user:
        logout_user()
        login_user(user)
        flash(f'Вы вошли как {user.username} (демо-режим)', 'success')
    else:
        flash(f'Демо-аккаунт "{username}" не найден', 'danger')
    return redirect(url_for('main.index'))
