from db import db

class Group(db.Model):
    __tablename__ = 'groups'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    curator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    leader_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    students = db.relationship('Student', backref='group', lazy=True)
    curator = db.relationship('User', foreign_keys=[curator_id], backref='curated_groups')
    leader = db.relationship('User', foreign_keys=[leader_id], backref='led_groups')

    def __repr__(self):
        return f"<Group {self.name}>"
