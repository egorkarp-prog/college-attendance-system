from db import db
from flask_login import UserMixin

class User(db.Model, UserMixin):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(20))
    telegram = db.Column(db.String(100))
    role = db.Column(db.String(50))
    password = db.Column(db.String(255))
    is_confirmed = db.Column(db.Boolean, default=False)
    cmk_id = db.Column(db.Integer, db.ForeignKey('cmks.id'))


    def __repr__(self):
        return f"<User {self.full_name}>"

