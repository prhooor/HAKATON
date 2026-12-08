from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed, FileRequired
from wtforms import (
    StringField, PasswordField, TextAreaField, SelectField,
    BooleanField, SubmitField
)
from wtforms.validators import (
    DataRequired, Email, EqualTo, Length, ValidationError
)

from app.models import User

# Запрещённые слова для фильтрации контента
FORBIDDEN_WORDS = [
    'наркотики', 'наркотик', 'наркотический', 'наркоман', 'наркоманка', 'наркоманша',
    'drug', 'drugs', 'наркотраф', 'наркосодержащий', 'наркосодержащее',
    'продажа наркотиков', 'купить наркотики', 'сдать наркотики', 'сдать полицию',
    'кокаин', 'героин', 'амфетамин', 'метамфетамин', 'опиат', 'опиум',
    'экстази', 'лсд', 'спайс', 'травка', 'трава', 'марихуана', 'каннабис',
    'мефедрон', 'буста', 'солвиг', 'соли',
    ' оружие', 'оружия', 'купить оружие', 'продать оружие', 'стрелять', 'убить', 'убийство',
    'теракт', 'террор', 'бомба', 'взрыв', 'взорвать',
    'суицид', 'повеситься', 'выпрыгнуть', 'смерть', 'убить себя',
    'проститутк', 'проституция', 'шлюх', 'тёлк', 'шлюх',
    'торговля людьми', 'раб', 'рабство',
    'экстремизм', 'экстремист', 'теракт',
]


class RegistrationForm(FlaskForm):
    """Форма регистрации пользователя."""
    username = StringField('Имя пользователя', validators=[
        DataRequired(message='Введите имя пользователя'),
        Length(min=3, max=80, message='Имя должно быть от 3 до 80 символов')
    ])
    email = StringField('Email', validators=[
        DataRequired(message='Введите email'),
        Email(message='Введите корректный email')
    ])
    password = PasswordField('Пароль', validators=[
        DataRequired(message='Введите пароль'),
        Length(min=6, message='Пароль должен быть не менее 6 символов')
    ])
    confirm_password = PasswordField('Подтверждение пароля', validators=[
        DataRequired(message='Подтвердите пароль'),
        EqualTo('password', message='Пароли не совпадают')
    ])
    submit = SubmitField('Зарегистрироваться')

    def validate_username(self, field):
        if User.query.filter_by(username=field.data).first():
            raise ValidationError('Это имя пользователя уже занято')

    def validate_email(self, field):
        if User.query.filter_by(email=field.data).first():
            raise ValidationError('Этот email уже зарегистрирован')


class LoginForm(FlaskForm):
    """Форма входа."""
    email = StringField('Email', validators=[
        DataRequired(message='Введите email'),
        Email(message='Введите корректный email')
    ])
    password = PasswordField('Пароль', validators=[
        DataRequired(message='Введите пароль')
    ])
    remember_me = BooleanField('Запомнить меня')
    submit = SubmitField('Войти')


class ComplaintForm(FlaskForm):
    """Форма создания/редактирования жалобы."""
    title = StringField('Заголовок', validators=[
        DataRequired(message='Введите заголовок'),
        Length(max=200, message='Максимум 200 символов')
    ])
    description = TextAreaField('Описание', validators=[
        DataRequired(message='Введите описание'),
        Length(min=10, max=2000, message='Минимум 10, максимум 2000 символов')
    ])
    category_id = SelectField('Категория', coerce=int, validators=[
        DataRequired(message='Выберите категорию')
    ])
    district_id = SelectField('Район', coerce=int, validators=[
        DataRequired(message='Выберите район')
    ])
    latitude = StringField('Широта', validators=[])
    longitude = StringField('Долгота', validators=[])
    photo = FileField('Фото', validators=[
        FileAllowed(['png', 'jpg', 'jpeg', 'gif', 'webp'], 'Разрешены только изображения'),
    ])
    submit = SubmitField('Отправить заявку')

    def validate_complaint_content(self, field):
        """Проверка заголовка и описания на запрещённые слова."""
        content = f"{self.title.data} {self.description.data}".lower()
        found_words = []
        for word in FORBIDDEN_WORDS:
            if word in content:
                found_words.append(word)
        if found_words:
            raise ValidationError('Ваша заявка содержит запрещённые слова. Пожалуйста, переформулируйте текст.')


class StatusForm(FlaskForm):
    """Форма смены статуса жалобы."""
    status = SelectField('Статус', choices=[
        ('pending', 'Ожидает'),
        ('in_progress', 'В работе'),
        ('resolved', 'Решено')
    ], validators=[DataRequired()])
    submit = SubmitField('Сохранить')


class FilterForm(FlaskForm):
    """Форма фильтрации жалоб."""
    category_id = SelectField('Категория', coerce=int, default='')
    status = SelectField('Статус', choices=[
        ('', 'Все'),
        ('pending', 'Ожидает'),
        ('in_progress', 'В работе'),
        ('resolved', 'Решено')
    ], default='')
    district_id = SelectField('Район', coerce=int, default='')
    submit = SubmitField('Фильтровать')
