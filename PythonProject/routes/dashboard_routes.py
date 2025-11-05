from flask import send_file
from openpyxl import load_workbook
from io import BytesIO
from openpyxl import Workbook
import pandas as pd
import os
import csv
import io
from werkzeug.utils import secure_filename
from flask import current_app
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from db import db
from models.student import Student
from models.group import Group
from models.absence import Absence
from models.user import User
from datetime import datetime

ALLOWED_EXTENSIONS = {'csv'}
# === Блюпринт ===
dashboard_bp = Blueprint('dashboard', __name__)

# ===== Главная =====
@dashboard_bp.route('/')
@login_required
def index():
    return render_template(
        'dashboard.html',
        user=current_user,
        students_count=Student.query.count(),
        groups_count=Group.query.count(),
        absences_count=Absence.query.count()
    )

# ===== Студенты =====
@dashboard_bp.route('/students')
@login_required
def students_list():
    if current_user.role == 'curator':
        # Куратор видит только студентов из своих групп
        students = Student.query.join(Group).filter(Group.curator_id == current_user.id).all()
    else:
        students = Student.query.all()

    return render_template('students_list.html', students=students)


@dashboard_bp.route('/students/add', methods=['GET', 'POST'])
@login_required
def add_student():
    groups = Group.query.order_by(Group.name).all()

    if request.method == 'POST':
        full_name = request.form.get('full_name')
        group_id = request.form.get('group_id')

        if not full_name or not group_id:
            flash('Пожалуйста, заполните все поля.', 'danger')
            return redirect(url_for('dashboard.add_student'))

        student = Student(full_name=full_name, group_id=int(group_id))
        db.session.add(student)
        db.session.commit()
        flash('✅ Студент успешно добавлен.', 'success')
        return redirect(url_for('dashboard.students_list'))

    return render_template('add_student.html', groups=groups, user=current_user)

@dashboard_bp.route('/students/upload', methods=['GET', 'POST'])
@login_required
def upload_students():
    groups = Group.query.order_by(Group.name).all()

    if request.method == 'POST':
        group_id = request.form.get('group_id')
        file = request.files.get('file')

        if not group_id or not file:
            flash('❌ Укажите группу и выберите файл.', 'danger')
            return redirect(url_for('dashboard.upload_students'))

        ext = file.filename.rsplit('.', 1)[-1].lower()

        try:
            students_list = []

            if ext == 'csv':
                stream = io.StringIO(file.stream.read().decode('utf-8'))
                reader = csv.reader(stream)
                students_list = [row[0].strip() for row in reader if row]
            elif ext == 'xlsx':
                df = pd.read_excel(file)
                students_list = df.iloc[:, 0].dropna().astype(str).tolist()
            else:
                flash('⚠️ Поддерживаются только файлы CSV и XLSX.', 'warning')
                return redirect(url_for('dashboard.upload_students'))

            count = 0
            for name in students_list:
                if name:
                    student = Student(full_name=name.strip(), group_id=int(group_id))
                    db.session.add(student)
                    count += 1

            db.session.commit()
            flash(f'✅ Успешно добавлено студентов: {count}', 'success')
            return redirect(url_for('dashboard.students_list'))

        except Exception as e:
            db.session.rollback()
            flash(f'⚠️ Ошибка при загрузке файла: {e}', 'danger')
            return redirect(url_for('dashboard.upload_students'))

    return render_template('upload_students.html', groups=groups, user=current_user)

@dashboard_bp.route('/students/edit/<int:student_id>', methods=['GET', 'POST'])
@login_required
def edit_student(student_id):
    student = Student.query.get_or_404(student_id)

    # 🔒 Проверка доступа
    if current_user.role == 'curator' and student.group.curator_id != current_user.id:
        flash('Нет доступа к этой группе.', 'danger')
        return redirect(url_for('dashboard.students_list'))

    if request.method == 'POST':
        student.full_name = request.form['full_name']
        student.group_id = request.form['group_id']
        db.session.commit()
        flash('Данные студента обновлены!', 'success')
        return redirect(url_for('dashboard.students_list'))

    groups = Group.query.all()
    return render_template('edit_student.html', student=student, groups=groups)


@dashboard_bp.route('/students/delete/<int:student_id>', methods=['POST'])
@login_required
def delete_student(student_id):
    student = Student.query.get_or_404(student_id)

    try:
        db.session.delete(student)
        db.session.commit()
        flash('Студент успешно удалён.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при удалении: {e}', 'danger')

    return redirect(url_for('dashboard.students_list'))


# ===== Группы =====
@dashboard_bp.route('/groups')
@login_required
def groups_list():
    if current_user.role == 'curator':
        # Куратор видит только свои группы
        groups = Group.query.filter_by(curator_id=current_user.id).all()
    else:
        # Админ и старосты видят все группы
        groups = Group.query.all()

    return render_template('groups_list.html', groups=groups)


@dashboard_bp.route('/groups/add', methods=['GET', 'POST'])
@login_required
def add_group():
    if current_user.role not in ['admin', 'curator']:
        flash('Нет доступа.', 'danger')
        return redirect(url_for('dashboard.groups_list'))

    if request.method == 'POST':
        name = request.form.get('name')
        curator_id = request.form.get('curator_id') if current_user.role == 'admin' else current_user.id  # ✅ куратор сам себе
        if name:
            new_group = Group(name=name, curator_id=curator_id)
            db.session.add(new_group)
            db.session.commit()
            flash('Группа успешно добавлена!', 'success')
            return redirect(url_for('dashboard.groups_list'))
        else:
            flash('Введите название группы.', 'danger')

    curators = []
    if current_user.role == 'admin':
        curators = User.query.filter_by(role='curator', is_confirmed=True).all()

    return render_template('groups_add.html', curators=curators)

@dashboard_bp.route('/groups/edit/<int:group_id>', methods=['GET', 'POST'])
@login_required
def edit_group(group_id):
    group = Group.query.get_or_404(group_id)

    if request.method == 'POST':
        name = request.form.get('name')

        if not name:
            flash('Введите название группы.', 'danger')
            return redirect(url_for('dashboard.edit_group', group_id=group_id))

        if Group.query.filter(Group.name == name, Group.id != group_id).first():
            flash('Группа с таким названием уже существует.', 'warning')
            return redirect(url_for('dashboard.groups_list'))

        group.name = name
        db.session.commit()
        flash('✅ Группа успешно обновлена.', 'success')
        return redirect(url_for('dashboard.groups_list'))

    return render_template('group_form.html', group=group, action='edit', user=current_user)

@dashboard_bp.route('/groups/delete/<int:group_id>', methods=['POST'])
@login_required
def delete_group(group_id):
    group = Group.query.get_or_404(group_id)

    if group.students and len(group.students) > 0:
        flash('❌ Нельзя удалить группу, в которой есть студенты.', 'danger')
        return redirect(url_for('dashboard.groups_list'))

    db.session.delete(group)
    db.session.commit()
    flash('🗑️ Группа успешно удалена.', 'success')
    return redirect(url_for('dashboard.groups_list'))

# ===== Пропуски =====
@dashboard_bp.route('/absences')
@login_required
def absences_list():
    absences = Absence.query.order_by(Absence.date.desc()).all()
    return render_template('absences.html', absences=absences, user=current_user)


@dashboard_bp.route('/absences/add', methods=['GET', 'POST'])
@login_required
def add_absence():
    students = Student.query.all()

    if request.method == 'POST':
        try:
            student_id = int(request.form['student_id'])
            date_str = request.form['date']
            if 'T' in date_str:
                date = datetime.strptime(date_str, '%Y-%m-%dT%H:%M')
            else:
                date = datetime.strptime(date_str, '%Y-%m-%d')

            reason = request.form['reason']
            lessons_count = int(request.form.get('lessons_count', 1))

            new_absence = Absence(
                student_id=student_id,
                date=date,
                reason=reason,
                lessons_count=lessons_count
            )

            db.session.add(new_absence)
            db.session.commit()
            flash('✅ Пропуск успешно добавлен!', 'success')
            return redirect(url_for('dashboard.absences_list'))
        except Exception as e:
            db.session.rollback()
            flash(f'⚠ Ошибка при добавлении: {e}', 'danger')

    return render_template('add_absence.html', students=students)


@dashboard_bp.route('/absences/edit/<int:absence_id>', methods=['GET', 'POST'])
@login_required
def edit_absence(absence_id):
    absence = Absence.query.get_or_404(absence_id)
    students = Student.query.all()

    if request.method == 'POST':
        try:
            absence.student_id = int(request.form['student_id'])
            date_str = request.form['date']
            if 'T' in date_str:
                date = datetime.strptime(date_str, '%Y-%m-%dT%H:%M')
            else:
                date = datetime.strptime(date_str, '%Y-%m-%d')

            absence.reason = request.form['reason']
            absence.lessons_count = int(request.form.get('lessons_count', 1))

            db.session.commit()
            flash('✅ Пропуск обновлён!', 'success')
            return redirect(url_for('dashboard.absences_list'))
        except Exception as e:
            db.session.rollback()
            flash(f'⚠ Ошибка при обновлении: {e}', 'danger')

    return render_template('edit_absence.html', absence=absence, students=students)


@dashboard_bp.route('/absences/delete/<int:absence_id>', methods=['POST'])
@login_required
def delete_absence(absence_id):
    absence = Absence.query.get_or_404(absence_id)
    db.session.delete(absence)
    db.session.commit()
    flash('🗑 Пропуск удалён.', 'success')
    return redirect(url_for('dashboard.absences_list'))

# ===== Настройки =====
@dashboard_bp.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    if request.method == 'POST':
        full_name = request.form.get('full_name')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if not full_name:
            flash('Поле "ФИО" не может быть пустым.', 'danger')
            return redirect(url_for('dashboard.settings'))

        current_user.full_name = full_name

        if password:
            if password != confirm_password:
                flash('Пароли не совпадают.', 'danger')
                return redirect(url_for('dashboard.settings'))
            current_user.set_password(password)

        db.session.commit()
        flash('✅ Настройки успешно сохранены.', 'success')
        return redirect(url_for('dashboard.settings'))

    return render_template('settings.html', user=current_user)

# ===== Вспомогательная функция =====
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'gif'}
# Подтверждение кураторов (админ подтверждает)
@dashboard_bp.route('/confirm_curators')
@login_required
def confirm_curators():
    if current_user.role != 'admin':
        flash('⛔ У вас нет прав для просмотра этой страницы.', 'danger')
        return redirect(url_for('dashboard.index'))

    curators = User.query.filter_by(role='curator', is_confirmed=False).all()
    return render_template('confirm_curators.html', curators=curators, user=current_user)

# Подтверждение старост (куратор подтверждает)
@dashboard_bp.route('/confirm_leaders')
@login_required
def confirm_leaders():
    if current_user.role != 'curator':
        flash('⛔ У вас нет прав для просмотра этой страницы.', 'danger')
        return redirect(url_for('dashboard.index'))

    leaders = User.query.filter_by(role='leader', is_confirmed=False).all()
    return render_template('confirm_leaders.html', leaders=leaders, user=current_user)


@dashboard_bp.route('/confirm_leader/<int:user_id>')
@login_required
def confirm_leader(user_id):
    if current_user.role != 'curator':
        flash('⛔ Доступ запрещён.', 'danger')
        return redirect(url_for('dashboard.index'))

    leader = User.query.get_or_404(user_id)
    leader.is_confirmed = True
    leader.confirmed_by_id = current_user.id
    db.session.commit()

    flash(f'✅ Староста {leader.full_name} подтверждён.', 'success')
    return redirect(url_for('dashboard.confirm_leaders'))

# -------------------- ПАНЕЛЬ АДМИНИСТРАТОРА --------------------
@dashboard_bp.route('/admin')
@login_required
def admin_dashboard():
    # доступ только админу
    if current_user.role != 'admin':
        return redirect(url_for('dashboard.index'))

    curators = User.query.filter_by(role='curator').all()
    unconfirmed_curators = User.query.filter_by(role='curator', is_confirmed=False).all()
    total_users = User.query.count()
    total_groups = Group.query.count()
    total_students = Student.query.count()

    return render_template('admin_dashboard.html',
                           curators=curators,
                           unconfirmed_curators=unconfirmed_curators,
                           total_users=total_users,
                           total_groups=total_groups,
                           total_students=total_students)


@dashboard_bp.route('/confirm_curator/<int:curator_id>')
@login_required
def confirm_curator(curator_id):
    if current_user.role != 'admin':
        return redirect(url_for('dashboard.index'))

    curator = User.query.get_or_404(curator_id)
    curator.is_confirmed = True
    db.session.commit()
    flash(f"✅ Куратор {curator.full_name} подтвержден!", "success")
    return redirect(url_for('dashboard.admin_dashboard'))
# ==========================================
@dashboard_bp.route('/group_analytics', methods=['GET', 'POST'])
@login_required
def group_analytics():
    from models.group import Group
    from models.absence import Absence
    from models.student import Student

    # Только куратор или админ имеют доступ
    if current_user.role not in ['curator', 'admin']:
        flash('⛔ У вас нет доступа к аналитике.', 'danger')
        return redirect(url_for('dashboard.index'))

    groups = Group.query.order_by(Group.name).all()
    absences_data = None
    selected_group = None
    student_stats = []

    if request.method == 'POST':
        group_id = request.form.get('group_id')
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')

        if not group_id or not start_date or not end_date:
            flash('❌ Укажите все параметры для фильтрации.', 'danger')
            return redirect(url_for('dashboard.group_analytics'))

        selected_group = Group.query.get(group_id)
        if not selected_group:
            flash('⚠️ Группа не найдена.', 'warning')
            return redirect(url_for('dashboard.group_analytics'))

        # Получаем студентов выбранной группы
        students = Student.query.filter_by(group_id=group_id).all()
        total_excused = 0
        total_unexcused = 0

        for student in students:
            # Пропуски этого студента
            absences = Absence.query.filter(
                Absence.student_id == student.id,
                Absence.date.between(start_date, end_date)
            ).all()

            excused = sum(1 for a in absences if a.reason and 'ув' in a.reason.lower())
            unexcused = len(absences) - excused
            total_excused += excused
            total_unexcused += unexcused

            student_stats.append({
                "student": student.full_name,
                "excused": excused,
                "unexcused": unexcused,
                "total": len(absences)
            })

        absences_data = {
            "total_excused": total_excused,
            "total_unexcused": total_unexcused,
            "total": total_excused + total_unexcused
        }

    return render_template(
        'group_analytics.html',
        groups=groups,
        absences_data=absences_data,
        selected_group=selected_group,
        student_stats=student_stats,
        user=current_user
    )
@dashboard_bp.route('/curator_stats')
@login_required
def curator_stats():
    from models.user import User
    from models.group import Group
    from models.student import Student
    from models.absence import Absence

    # Только администратор может смотреть статистику по кураторам
    if current_user.role != 'admin':
        flash('⛔ У вас нет доступа к статистике кураторов.', 'danger')
        return redirect(url_for('dashboard.index'))

    curators = User.query.filter_by(role='curator').all()
    curator_data = []

    for curator in curators:
        groups = Group.query.filter_by(curator_id=curator.id).all()
        group_ids = [g.id for g in groups]
        students = Student.query.filter(Student.group_id.in_(group_ids)).all()
        student_ids = [s.id for s in students]

        absences = Absence.query.filter(Absence.student_id.in_(student_ids)).all()
        total_absences = len(absences)
        excused = sum(1 for a in absences if a.reason and 'ув' in a.reason.lower())
        unexcused = total_absences - excused

        curator_data.append({
            "curator": curator.full_name,
            "groups_count": len(groups),
            "students_count": len(students),
            "total_absences": total_absences,
            "excused": excused,
            "unexcused": unexcused
        })

    return render_template(
        'curator_stats.html',
        curator_data=curator_data,
        user=current_user
    )

# --- Аналитика по студентам ---
@dashboard_bp.route('/student_analytics', methods=['GET', 'POST'])
@login_required
def student_analytics():
    from models.student import Student
    from models.absence import Absence
    from datetime import datetime

    students = Student.query.all()
    absences_data = None
    selected_student = None

    if request.method == 'POST':
        student_id = request.form.get('student_id')
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')

        if not (student_id and start_date and end_date):
            flash('Пожалуйста, заполните все поля', 'warning')
            return redirect(url_for('dashboard.student_analytics'))

        selected_student = Student.query.get(student_id)
        if not selected_student:
            flash('Студент не найден', 'danger')
            return redirect(url_for('dashboard.student_analytics'))

        start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
        end_date = datetime.strptime(end_date, "%Y-%m-%d").date()

        absences = Absence.query.filter(
            Absence.student_id == selected_student.id,
            Absence.date.between(start_date, end_date)
        ).all()

        total_excused = len([a for a in absences if a.reason.lower().startswith('уваж')])
        total_unexcused = len(absences) - total_excused

        absences_data = {
            'total': len(absences),
            'total_excused': total_excused,
            'total_unexcused': total_unexcused
        }

    return render_template(
        'student_analytics.html',
        students=students,
        selected_student=selected_student,
        absences_data=absences_data,
        user=current_user
    )
@dashboard_bp.route('/cmk_stats')
@login_required
def cmk_stats():
    from models.cmk import Cmk
    from models.user import User
    from models.group import Group
    from models.student import Student
    from models.absence import Absence

    if current_user.role != 'admin':
        flash('⛔ Доступ запрещён. Только администратор может просматривать статистику по ЦМК.', 'danger')
        return redirect(url_for('dashboard.index'))

    cmks = Cmk.query.order_by(Cmk.name).all()
    cmk_data = []

    for cmk in cmks:
        curators = User.query.filter_by(role='curator', cmk_id=cmk.id).all()
        curator_ids = [c.id for c in curators]

        groups = Group.query.filter(Group.curator_id.in_(curator_ids)).all()
        group_ids = [g.id for g in groups]

        students = Student.query.filter(Student.group_id.in_(group_ids)).all()
        student_ids = [s.id for s in students]

        absences = Absence.query.filter(Absence.student_id.in_(student_ids)).all()
        total_absences = len(absences)
        excused = sum(1 for a in absences if a.reason and 'ув' in a.reason.lower())
        unexcused = total_absences - excused

        cmk_data.append({
            "cmk": cmk.name,
            "curators_count": len(curators),
            "students_count": len(students),
            "total_absences": total_absences,
            "excused": excused,
            "unexcused": unexcused
        })

    return render_template('cmk_stats.html', cmk_data=cmk_data, user=current_user)
@dashboard_bp.route('/export/students')
@login_required
def export_students():
    from models.student import Student
    from models.group import Group
    from models.user import User

    if current_user.role != 'admin':
        flash('⛔ Только администратор может экспортировать данные.', 'danger')
        return redirect(url_for('dashboard.index'))

    # Создаём Excel-файл в памяти
    wb = Workbook()
    ws = wb.active
    ws.title = "Студенты"

    # Заголовки
    ws.append(["ID", "ФИО", "Группа", "Куратор", "Количество пропусков"])

    students = Student.query.all()

    for s in students:
        group = Group.query.get(s.group_id)
        curator = User.query.get(group.curator_id) if group else None
        ws.append([
            s.id,
            s.full_name,
            group.name if group else "—",
            curator.full_name if curator else "—",
            len(s.absences)
        ])

    # Сохраняем файл в память
    file_stream = BytesIO()
    wb.save(file_stream)
    file_stream.seek(0)

    return send_file(
        file_stream,
        as_attachment=True,
        download_name="students_export.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
from openpyxl import load_workbook
import os

@dashboard_bp.route('/import/students', methods=['GET', 'POST'])
@login_required
def import_students():
    if current_user.role != 'admin':
        flash('⛔ Доступ запрещён. Только администратор может импортировать студентов.', 'danger')
        return redirect(url_for('dashboard.index'))

    message = None

    if request.method == 'POST':
        file = request.files.get('file')
        if not file:
            message = "⚠️ Файл не выбран."
        else:
            filename = os.path.join('uploads', file.filename)
            os.makedirs('uploads', exist_ok=True)
            file.save(filename)

            try:
                wb = load_workbook(filename)
                ws = wb.active

                from models.student import Student
                from models.group import Group
                from db import db

                count = 0
                for row in ws.iter_rows(min_row=2, values_only=True):  # пропускаем заголовок
                    full_name, group_name = row[:2]

                    if not full_name or not group_name:
                        continue

                    group = Group.query.filter_by(name=group_name).first()
                    if not group:
                        group = Group(name=group_name)
                        db.session.add(group)
                        db.session.commit()

                    student = Student(full_name=full_name, group_id=group.id)
                    db.session.add(student)
                    count += 1

                db.session.commit()
                message = f"✅ Импортировано студентов: {count}"
            except Exception as e:
                message = f"❌ Ошибка при импорте: {e}"

    return render_template('import_students.html', message=message)
