from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user

from app.models import User
from app.forms import RegistrationForm, LoginForm

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Регистрация нового пользователя."""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(username=form.username.data, email=form.email.data)
        user.set_password(form.password.data)
        from app import db
        db.session.add(user)
        db.session.commit()
        flash('Регистрация успешна. Войдите в систему.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/register.html', form=form, title='Регистрация')


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Вход в систему."""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user is None or not user.check_password(form.password.data):
            flash('Неверный email или пароль', 'danger')
            return redirect(url_for('auth.login'))

        login_user(user, remember=form.remember_me.data)
        next_page = request.args.get('next')
        flash(f'Добро пожаловать, {user.username}!', 'success')
        return redirect(next_page or url_for('main.index'))

    return render_template('auth/login.html', form=form, title='Вход')


@auth_bp.route('/logout')
@login_required
def logout():
    """Выход из системы."""
    logout_user()
    flash('Вы вышли из системы', 'info')
    return redirect(url_for('main.index'))


@auth_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """Личный кабинет пользователя."""
    from app import db
    from app.models import Complaint, Notification

    # Получение уведомлений пользователя
    notifications = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(Notification.created_at.desc()).limit(20).all()

    # Получение жалоб пользователя
    user_complaints = Complaint.query.filter_by(
        user_id=current_user.id
    ).order_by(Complaint.created_at.desc()).all()

    if request.method == 'POST' and 'mark_read' in request.form:
        notif_id = request.form.get('notif_id')
        notification = Notification.query.get(notif_id)
        if notification and notification.user_id == current_user.id:
            notification.is_read = True
            db.session.commit()
            flash('Уведомление прочитано', 'success')

    if request.method == 'POST' and 'mark_all_read' in request.form:
        Notification.query.filter_by(user_id=current_user.id, is_read=False).update(
            {'is_read': True}
        )
        db.session.commit()
        flash('Все уведомления прочитаны', 'success')

    return render_template(
        'auth/profile.html',
        user=current_user,
        complaints=user_complaints,
        notifications=notifications,
        title='Личный кабинет'
    )
