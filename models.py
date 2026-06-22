# models.py
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Index, UniqueConstraint


db = SQLAlchemy()


class Reservation(db.Model):
    __tablename__ = 'reservations'

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    type_ticket = db.Column(db.String(50), nullable=False)
    categorie = db.Column(db.String(50), nullable=False)
    quantite = db.Column(db.Integer, nullable=False)
    prix_unitaire = db.Column(db.Float, nullable=False)
    total_fcfa = db.Column(db.Float, nullable=False)
    statut = db.Column(
    db.String(20),
    nullable=False,
    default="en_attente"
)
    date_reservation = db.Column(db.DateTime, default=datetime.utcnow)

    # Champs manquants
    qr_code = db.Column(db.String(255), nullable=True)
    qr_generated_at = db.Column(db.DateTime, nullable=True)
    is_used = db.Column(db.Boolean, default=False)
    used_at = db.Column(db.DateTime, nullable=True)

    # Champs pour le QR code
    qr_code = db.Column(db.String(50), unique=True, nullable=True, index=True)
    qr_generated_at = db.Column(db.DateTime, nullable=True)
    is_used = db.Column(db.Boolean, default=False, index=True)
    used_at = db.Column(db.DateTime, nullable=True)

    __table_args__ = (
        Index('idx_reservation_statut_date', 'statut', 'date_reservation'),
        Index('idx_reservation_categorie_statut', 'categorie', 'statut'),
        UniqueConstraint('qr_code', name='uq_reservation_qr_code'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_unicode_ci'}
    )
    def __repr__(self):
        return f"<Reservation {self.id} - {self.nom} - {self.categorie}>"


class ContactMessage(db.Model):
    __tablename__ = "messages_contact"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nom = db.Column(db.String(100), nullable=False, index=True)
    numero = db.Column(db.String(30), nullable=True)
    email = db.Column(db.String(120), nullable=False, index=True)
    message = db.Column(db.Text, nullable=False)
    lu = db.Column(db.Boolean, default=False, index=True)
    date_envoi = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        Index('idx_message_lu_date', 'lu', 'date_envoi'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_unicode_ci'}
    )

    def __repr__(self):
        return f"<ContactMessage {self.id} - {self.nom}>"