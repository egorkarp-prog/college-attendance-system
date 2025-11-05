from flask import Flask, redirect, url_for
from flask_login import LoginManager
from db import db
from routes.auth_routes import auth_bp
from routes.dashboard_routes import dashboard_bp
from config import Config
from models.user import User
from models.group import Group
from models.student import Student
from models.absence import Absence
from models.cmk import Cmk
# === Создание приложения ===
app = Flask(__name__)
app.config.from_object(Config)

# === Инициализация базы ===
db.init_app(app)

# === Настройка Flask-Login ===
login_manager = LoginManager(app)
login_manager.login_view = 'auth.login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# === Регистрация блюпринтов ===
app.register_blueprint(auth_bp, url_prefix='/auth')
app.register_blueprint(dashboard_bp, url_prefix='/dashboard')

# === Главная страница ===
@app.route('/')
def home():
    return redirect(url_for('auth.register_student'))

# === Создание таблиц ===
with app.app_context():
    db.create_all()

# === Запуск приложения ===
if __name__ == '__main__':
    app.run(debug=True)
