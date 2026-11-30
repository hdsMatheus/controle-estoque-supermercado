# Modelo de Auditoria do sistema de controle de estoque
from datetime import datetime
from app import db


class Auditoria(db.Model):
    """Modelo que representa um registro de auditoria (log de ações)."""
    __tablename__ = 'auditoria'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    codigo_anonimo = db.Column(db.String(100), nullable=True)
    acao = db.Column(db.String(100), nullable=False)
    entidade = db.Column(db.String(100), nullable=False)
    entidade_id = db.Column(db.Integer, nullable=True)
    detalhes = db.Column(db.Text, nullable=True)
    data_hora = db.Column(db.DateTime, default=datetime.now)

    def __repr__(self):
        return f'<Auditoria {self.acao} - {self.entidade} ID: {self.entidade_id}>'
