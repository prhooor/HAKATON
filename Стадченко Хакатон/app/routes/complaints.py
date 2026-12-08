import os
import uuid
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, current_app
from flask_login import login_required, current_user
from sqlalchemy import func

from app import db
from app.models import Complaint, Category, District, Notification, User, ComplaintRating
from app.forms import ComplaintForm, FilterForm

complaints_bp = Blueprint('complaints', __name__)


def allowed_file(filename):
    """Проверка разрешённого расширения файла."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']


def save_photo(file):
    """Сохранение загруженного фото и возвращение имени файла."""
    if file and allowed_file(file.filename):
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = f'{uuid.uuid4().hex}.{ext}'
        filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        return filename
    return None


@complaints_bp.route('/complaints')
def list_complaints():
    """Список всех жалоб с фильтрами."""
    form = FilterForm()
    form.category_id.choices = [(c.id, c.name) for c in Category.query.order_by(Category.name).all()]
    form.category_id.choices.insert(0, ('', 'Все категории'))
    form.district_id.choices = [(d.id, d.name) for d in District.query.order_by(District.name).all()]
    form.district_id.choices.insert(0, ('', 'Все районы'))

    # Заполняем значения из запроса
    form.category_id.data = request.args.get('category_id', '')
    form.status.data = request.args.get('status', '')
    form.district_id.data = request.args.get('district_id', '')

    query = Complaint.query

    # Применяем фильтры
    category_id = request.args.get('category_id')
    if category_id and category_id != '':
        query = query.filter_by(category_id=int(category_id))

    status = request.args.get('status')
    if status:
        query = query.filter_by(status=status)

    district_id = request.args.get('district_id')
    if district_id and district_id != '':
        query = query.filter_by(district_id=int(district_id))

    complaints = query.order_by(Complaint.created_at.desc()).all()

    # Для админов сортируем по количеству лайков (убывание)
    if current_user.is_authenticated and current_user.role == 'admin':
        complaints.sort(key=lambda c: c.get_score(), reverse=True)

    return render_template(
        'complaints/list.html',
        complaints=complaints,
        form=form,
        title='Жалобы'
    )


@complaints_bp.route('/complaints/api')
def complaints_api():
    """API для получения жалоб в формате JSON (для карты)."""
    complaints = Complaint.query.order_by(Complaint.created_at.desc()).all()
    data = []
    for c in complaints:
        data.append({
            'id': c.id,
            'title': c.title,
            'description': c.description[:100],
            'status': c.status,
            'status_display': c.get_status_display(),
            'category': c.category.slug if c.category else '',
            'category_name': c.category.name if c.category else '',
            'district': c.district.name if c.district else '',
            'latitude': c.latitude,
            'longitude': c.longitude,
            'photo': url_for('static', filename=f'uploads/{c.photo}') if c.photo else None,
            'created_at': c.created_at.strftime('%d.%m.%Y %H:%M'),
            'author': c.author.username if c.author else 'Аноним',
            'url': url_for('complaints.detail', complaint_id=c.id)
        })
    return jsonify(data)


@complaints_bp.route('/complaints/<int:complaint_id>/rate', methods=['POST'])
@login_required
def rate_complaint(complaint_id):
    """Голос за/против жалобы."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        return jsonify({'error': 'Жалоба не найдена'}), 404

    data = request.get_json()
    is_like = data.get('is_like')  # True = лайк, False = дизлайк

    if is_like is None or not isinstance(is_like, bool):
        return jsonify({'error': 'Некорректный голос'}), 400

    # Проверка: голосовал ли уже пользователь
    if complaint.has_voted(current_user.id):
        # Если уже голосовал, меняем голос
        existing = ComplaintRating.query.filter_by(
            complaint_id=complaint_id, user_id=current_user.id
        ).first()
        old_is_like = existing.is_like
        existing.is_like = is_like
        db.session.commit()
        return jsonify({
            'message': 'Голос обновлён',
            'score': complaint.get_score(),
            'total': complaint.get_total_votes(),
            'percentage': complaint.get_score_percentage()
        })

    # Создание нового голоса
    new_vote = ComplaintRating(
        complaint_id=complaint_id,
        user_id=current_user.id,
        is_like=is_like
    )
    db.session.add(new_vote)
    db.session.commit()

    return jsonify({
        'message': 'Спасибо за ваш голос!',
        'score': complaint.get_score(),
        'total': complaint.get_total_votes(),
        'percentage': complaint.get_score_percentage()
    })


@complaints_bp.route('/complaints/<int:complaint_id>/rating')
def get_rating(complaint_id):
    """Получить статистику голосов."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        return jsonify({'error': 'Жалоба не найдена'}), 404

    return jsonify({
        'score': complaint.get_score(),
        'total': complaint.get_total_votes(),
        'percentage': complaint.get_score_percentage()
    })


@complaints_bp.route('/complaints/create', methods=['GET', 'POST'])
@login_required
def create():
    """Создание новой жалобы."""
    form = ComplaintForm()
    form.category_id.choices = [(c.id, c.name) for c in Category.query.order_by(Category.name).all()]
    form.district_id.choices = [(d.id, d.name) for d in District.query.order_by(District.name).all()]

    if form.validate_on_submit():
        # Проверка на запрещённые слова
        content = f"{form.title.data} {form.description.data}".lower()
        forbidden_words = [
            'наркотики', 'наркотик', 'наркотический', 'наркоман', 'наркоманка', 'наркоманша',
            'drug', 'drugs', 'наркосодержащ', 'кокаин', 'героин', 'амфетамин', 'метамфетамин',
            'опиат', 'опиум', 'экстази', 'лсд', 'спайс', 'травка', 'трава', 'марихуана', 'каннабис',
            'мефедрон', 'буста', 'солвиг', 'соли', 'оружие', 'оружия', 'стрелять', 'убить', 'убийство',
            'теракт', 'террор', 'бомба', 'взрыв', 'взорвать', 'суицид', 'повеситься', 'выпрыгнуть',
            'смерть', 'проститутк', 'проституция', 'шлюх', 'торговля людьми', 'раб', 'рабство',
            'экстремизм', 'экстремист',
        ]
        for word in forbidden_words:
            if word in content:
                flash('Ваша заявка содержит запрещённые слова. Пожалуйста, переформулируйте текст.', 'danger')
                return render_template('complaints/create.html', form=form, title='Новая заявка')

        # Попытка получить координаты из формы или GeoJSON
        latitude = request.form.get('latitude', type=float)
        longitude = request.form.get('longitude', type=float)

        # Если координаты не переданы, берём центр района
        district = District.query.get(form.district_id.data)
        if district:
            latitude = latitude or district.center_lat
            longitude = longitude or district.center_lng

        complaint = Complaint(
            title=form.title.data,
            description=form.description.data,
            category_id=form.category_id.data,
            district_id=form.district_id.data,
            latitude=latitude,
            longitude=longitude,
            user_id=current_user.id
        )

        # Обработка фото
        photo_file = request.files.get('photo')
        if photo_file and photo_file.filename:
            filename = save_photo(photo_file)
            if filename:
                complaint.photo = filename

        db.session.add(complaint)
        db.session.commit()

        # Создание уведомления для админов
        admins = User.query.filter_by(role='admin').all()
        for admin in admins:
            notif = Notification(
                user_id=admin.id,
                complaint_id=complaint.id,
                message=f'Новая жалоба "{complaint.title}" от {current_user.username}',
                is_read=False
            )
            db.session.add(notif)
        db.session.commit()

        flash('Заявка успешно отправлена!', 'success')
        return redirect(url_for('complaints.detail', complaint_id=complaint.id))

    return render_template('complaints/create.html', form=form, title='Новая заявка')


@complaints_bp.route('/complaints/<int:complaint_id>')
def detail(complaint_id):
    """Просмотр деталей жалобы."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        flash('Заявка не найдена', 'danger')
        return redirect(url_for('complaints.list_complaints'))

    return render_template(
        'complaints/detail.html',
        complaint=complaint,
        title=f'Заявка: {complaint.title}'
    )


@complaints_bp.route('/complaints/<int:complaint_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(complaint_id):
    """Редактирование своей жалобы."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        flash('Заявка не найдена', 'danger')
        return redirect(url_for('complaints.list_complaints'))

    if complaint.user_id != current_user.id:
        flash('У вас нет прав для редактирования', 'danger')
        return redirect(url_for('complaints.detail', complaint_id=complaint_id))

    form = ComplaintForm()
    form.category_id.choices = [(c.id, c.name) for c in Category.query.order_by(Category.name).all()]
    form.district_id.choices = [(d.id, d.name) for d in District.query.order_by(District.name).all()]

    if form.validate_on_submit():
        # Проверка на запрещённые слова
        content = f"{form.title.data} {form.description.data}".lower()
        forbidden_words = [
            'наркотики', 'наркотик', 'наркотический', 'наркоман', 'наркоманка', 'наркоманша',
            'drug', 'drugs', 'наркосодержащ', 'кокаин', 'героин', 'амфетамин', 'метамфетамин',
            'опиат', 'опиум', 'экстази', 'лсд', 'спайс', 'травка', 'трава', 'марихуана', 'каннабис',
            'мефедрон', 'буста', 'солвиг', 'соли', 'оружие', 'оружия', 'стрелять', 'убить', 'убийство',
            'теракт', 'террор', 'бомба', 'взрыв', 'взорвать', 'суицид', 'повеситься', 'выпрыгнуть',
            'смерть', 'проститутк', 'проституция', 'шлюх', 'торговля людьми', 'раб', 'рабство',
            'экстремизм', 'экстремист',
        ]
        for word in forbidden_words:
            if word in content:
                flash('Ваша заявка содержит запрещённые слова. Пожалуйста, переформулируйте текст.', 'danger')
                return render_template('complaints/create.html', form=form, title='Редактирование заявки')

        complaint.title = form.title.data
        complaint.description = form.description.data
        complaint.category_id = form.category_id.data
        complaint.district_id = form.district_id.data

        # Обновление координат
        latitude = request.form.get('latitude', type=float)
        longitude = request.form.get('longitude', type=float)
        if latitude:
            complaint.latitude = latitude
        if longitude:
            complaint.longitude = longitude

        # Загрузка нового фото
        photo_file = request.files.get('photo')
        if photo_file and photo_file.filename:
            # Удаляем старое фото
            if complaint.photo:
                old_path = os.path.join(current_app.config['UPLOAD_FOLDER'], complaint.photo)
                if os.path.exists(old_path):
                    os.remove(old_path)
            filename = save_photo(photo_file)
            if filename:
                complaint.photo = filename

        db.session.commit()
        flash('Заявка обновлена', 'success')
        return redirect(url_for('complaints.detail', complaint_id=complaint_id))

    # Заполняем форму текущими данными
    form.title.data = complaint.title
    form.description.data = complaint.description
    form.category_id.data = complaint.category_id
    form.district_id.data = complaint.district_id

    return render_template('complaints/create.html', form=form, title='Редактирование заявки')


@complaints_bp.route('/complaints/<int:complaint_id>/delete', methods=['POST'])
@login_required
def delete(complaint_id):
    """Удаление своей жалобы."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        flash('Заявка не найдена', 'danger')
        return redirect(url_for('complaints.list_complaints'))

    if complaint.user_id != current_user.id:
        flash('У вас нет прав для удаления', 'danger')
        return redirect(url_for('complaints.detail', complaint_id=complaint_id))

    # Удаляем фото
    if complaint.photo:
        photo_path = os.path.join(current_app.config['UPLOAD_FOLDER'], complaint.photo)
        if os.path.exists(photo_path):
            os.remove(photo_path)

    db.session.delete(complaint)
    db.session.commit()
    flash('Заявка удалена', 'info')
    return redirect(url_for('complaints.list_complaints'))
