from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user

from app import db
from app.models import Complaint, Category, District, User, Notification
from app.forms import StatusForm

admin_bp = Blueprint('admin', __name__)


def admin_required(f):
    """Декоратор проверки прав администратора."""
    def wrapper_func(*args, **kwargs):
        if current_user.is_authenticated and current_user.role != 'admin':
            flash('Доступ запрещён. Нужны права администратора.', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    wrapper_func.__name__ = f.__name__
    return wrapper_func


@admin_bp.route('/')
@login_required
@admin_required
def dashboard():
    """Дашборд администратора."""
    # Общая статистика
    total = Complaint.query.count()
    pending = Complaint.query.filter_by(status='pending').count()
    in_progress = Complaint.query.filter_by(status='in_progress').count()
    resolved = Complaint.query.filter_by(status='resolved').count()

    # Новые жалобы (за последние 7 дней)
    from datetime import datetime, timedelta
    week_ago = datetime.utcnow() - timedelta(days=7)
    new_this_week = Complaint.query.filter(
        Complaint.created_at >= week_ago
    ).count()

    # Пользователи
    total_users = User.query.count()
    total_admins = User.query.filter_by(role='admin').count()

    # Последние жалобы
    recent = Complaint.query.order_by(Complaint.created_at.desc()).limit(10).all()

    # Нерешённые жалобы с наибольшим количеством лайков
    unresolved = Complaint.query.filter(
        Complaint.status != 'resolved'
    ).all()
    # Сортировка: pending first, then in_progress, then by score desc
    status_order = {'pending': 0, 'in_progress': 1}
    unresolved.sort(key=lambda c: (
        status_order.get(c.status, 2),
        -c.get_score()
    ))

    return render_template(
        'admin/dashboard.html',
        stats={
            'total': total,
            'pending': pending,
            'in_progress': in_progress,
            'resolved': resolved,
            'new_this_week': new_this_week,
            'users': total_users,
            'admins': total_admins
        },
        recent=recent,
        unresolved=unresolved,
        title='Панель администратора'
    )


@admin_bp.route('/complaints')
@login_required
@admin_required
def manage_complaints():
    """Управление всеми жалобами."""
    status_filter = request.args.get('status', '')
    query = Complaint.query

    if status_filter:
        query = query.filter_by(status=status_filter)

    complaints = query.all()

    # Сортировка: сначала pending, потом in_progress, потом resolved
    # Внутри каждой группы — по убыванию лайков (score)
    status_order = {'pending': 0, 'in_progress': 1, 'resolved': 2}
    complaints.sort(key=lambda c: (
        status_order.get(c.status, 3),
        -c.get_score()
    ))

    # Все пользователи для назначения
    users = User.query.all()

    return render_template(
        'admin/complaints.html',
        complaints=complaints,
        status_filter=status_filter,
        users=users,
        title='Управление жалобами'
    )


@admin_bp.route('/complaints/<int:complaint_id>/status', methods=['POST'])
@login_required
@admin_required
def change_status(complaint_id):
    """Смена статуса жалобы."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        flash('Заявка не найдена', 'danger')
        return redirect(url_for('admin.manage_complaints'))

    form_status = request.form.get('status')
    if not form_status or form_status not in ['pending', 'in_progress', 'resolved']:
        flash('Неверный статус', 'danger')
        return redirect(url_for('admin.manage_complaints'))

    old_status = complaint.status
    complaint.status = form_status
    db.session.commit()

    # Создание уведомления для автора жалобы
    if complaint.author:
        status_labels = {
            'pending': 'принята на обработку',
            'in_progress': 'переведена в статус "В работе"',
            'resolved': 'решена'
        }
        notif = Notification(
            user_id=complaint.author.id,
            complaint_id=complaint.id,
            message=f'Ваша заявка "{complaint.title}" {status_labels.get(form_status, "")}',
            is_read=False
        )
        db.session.add(notif)
        db.session.commit()

    flash(f'Статус заявки изменён на "{complaint.get_status_display()}"', 'success')
    return redirect(url_for('admin.manage_complaints'))


@admin_bp.route('/complaints/<int:complaint_id>/assign', methods=['POST'])
@login_required
@admin_required
def assign_complaint(complaint_id):
    """Назначение службы (пользователя) для жалобы."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        flash('Заявка не найдена', 'danger')
        return redirect(url_for('admin.manage_complaints'))

    assigned_to = request.form.get('assigned_to', type=int)
    complaint.assigned_to = assigned_to if assigned_to else None
    db.session.commit()

    # Уведомление назначенному
    if assigned_to and complaint.author:
        assignee = db.session.get(User, assigned_to)
        if assignee:
            notif = Notification(
                user_id=assignee.id,
                complaint_id=complaint.id,
                message=f'Вам назначена заявка: "{complaint.title}"',
                is_read=False
            )
            db.session.add(notif)
            db.session.commit()

    flash('Служба назначена', 'success')
    return redirect(url_for('admin.manage_complaints'))


@admin_bp.route('/notifications')
@login_required
@admin_required
def notifications():
    """Страница уведомлений администратора."""
    notifs = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(Notification.created_at.desc()).limit(50).all()

    return render_template(
        'admin/notifications.html',
        notifications=notifs,
        title='Уведомления'
    )


@admin_bp.route('/notifications/<int:notif_id>/read', methods=['POST'])
@login_required
@admin_required
def mark_read(notif_id):
    """Отметить уведомление как прочитанное."""
    notification = db.session.get(Notification, notif_id)
    if notification and notification.user_id == current_user.id:
        notification.is_read = True
        db.session.commit()
    return redirect(request.referrer or url_for('admin.notifications'))


@admin_bp.route('/notifications/read-all', methods=['POST'])
@login_required
@admin_required
def mark_all_read():
    """Отметить все уведомления как прочитанные."""
    Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).update({'is_read': True})
    db.session.commit()
    flash('Все уведомления прочитаны', 'success')
    return redirect(url_for('admin.notifications'))
