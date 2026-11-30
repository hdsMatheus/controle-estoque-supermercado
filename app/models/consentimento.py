# Modelo de Consentimento LGPD do sistema de controle de estoque
from datetime import datetime
from app import db


class Consentimento(db.Model):
    """Modelo que representa o consentimento do usuário (LGPD)."""
    __tablename__ = 'consentimento'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    data_consentimento = db.Column(db.DateTime, default=datetime.now)
    tipo = db.Column(db.String(50), nullable=False)
    detalhes = db.Column(db.Text, nullable=True)

    def __repr__(self):
        return f'<Consentimento {self.tipo} - Usuário ID: {self.usuario_id}>'
