from flask_login import logout_user
from flask import Blueprint, render_template, request, redirect, url_for, flash
from db import db
from models.user import User
from flask_bcrypt import Bcrypt
from flask_login import login_user
bcrypt = Bcrypt()
auth_bp = Blueprint('auth', __name__)

# 🔹 Регистрация старосты (студента)
@auth_bp.route('/register/student', methods=['GET', 'POST'])
def register_student():
    if request.method == 'POST':
        full_name = request.form['full_name']
        phone = request.form['phone']
        password = bcrypt.generate_password_hash(request.form['password']).decode('utf-8')

        user = User(full_name=full_name, phone=phone, role='leader', password=password)
        db.session.add(user)
        db.session.commit()
        flash('✅ Регистрация прошла успешно! Ожидайте подтверждения от куратора.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('register_student.html')

# 🔹 Регистрация куратора
@auth_bp.route('/register/curator', methods=['GET', 'POST'])
def register_curator():
    if request.method == 'POST':
        full_name = request.form['full_name']
        phone = request.form['phone']
        telegram = request.form['telegram']
        password = bcrypt.generate_password_hash(request.form['password']).decode('utf-8')

        user = User(full_name=full_name, phone=phone, telegram=telegram, role='curator', password=password)
        db.session.add(user)
        db.session.commit()
        flash('✅ Куратор зарегистрирован! Ожидайте подтверждения администратора.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('register_curator.html')

# 🔹 Вход в систему
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        phone = request.form.get("username")  # поле username в форме — это телефон
        password = request.form.get("password")

        user = User.query.filter_by(phone=phone).first()

        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            flash("✅ Добро пожаловать!", "success")
            return redirect(url_for('dashboard.index'))
        else:
            flash("❌ Неверный телефон или пароль", "danger")

    return render_template('login.html')
@auth_bp.route('/logout')
def logout():
    logout_user()
    flash('Вы вышли из системы.', 'info')
    return redirect(url_for('auth.login'))
# ==========================================
# ✅ Регистрация администратора (скрытая страница)
# ==========================================
from flask import abort, current_app
from flask_bcrypt import Bcrypt
from models.user import User  # если твоя модель лежит в models/user.py

@auth_bp.route('/register_admin', methods=['GET', 'POST'])
def register_admin():
    bcrypt = Bcrypt(current_app)

    # 🔒 Можно добавить простой "секретный ключ" в URL, чтобы никто лишний не зашёл:
    secret_key = request.args.get('key')
    if secret_key != "rinx2025":
        abort(403)  # доступ запрещён

    if request.method == 'POST':
        full_name = request.form.get('full_name')
        phone = request.form.get('phone')
        password = request.form.get('password')

        # Проверка на уникальность
        if User.query.filter_by(phone=phone).first():
            flash('Пользователь с таким номером уже существует!', 'danger')
            return redirect(url_for('auth.register_admin', key=secret_key))

        # Создаём админа
        new_admin = User(
            full_name=full_name,
            phone=phone,
            password=bcrypt.generate_password_hash(password).decode('utf-8'),
            role='admin'
        )
        db.session.add(new_admin)
        db.session.commit()
        flash('✅ Администратор успешно создан!', 'success')
        return redirect(url_for('auth.login'))

    return render_template('register_admin.html')

