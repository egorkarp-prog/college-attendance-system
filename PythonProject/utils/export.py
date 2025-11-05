import openpyxl
from routes import User

def export_users():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Users"
    ws.append(["ID", "ФИО", "Телефон", "Роль", "Статус"])

    users = User.query.all()
    for user in users:
        ws.append([user.id, user.full_name, user.phone, user.role, user.status])

    wb.save("users.xlsx")
