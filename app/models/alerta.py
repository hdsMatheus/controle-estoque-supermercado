# Modelo de Alerta do sistema de controle de estoque
from datetime import datetime
from app import db


class Alerta(db.Model):
    """Modelo que representa um alerta do sistema (validade ou estoque mínimo)."""
    __tablename__ = 'alerta'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    produto_id = db.Column(db.Integer, db.ForeignKey('produto.id'), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)  # VALIDADE ou ESTOQUE_MINIMO
    mensagem = db.Column(db.Text, nullable=False)
    enviado = db.Column(db.Boolean, default=False)
    tentativas_envio = db.Column(db.Integer, default=0)
    data_criacao = db.Column(db.DateTime, default=datetime.now)

    def __repr__(self):
        return f'<Alerta {self.tipo} - Produto ID: {self.produto_id}>'
