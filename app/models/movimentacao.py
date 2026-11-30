# Modelo de Movimentação do sistema de controle de estoque
from datetime import datetime
from app import db


class Movimentacao(db.Model):
    """Modelo que representa uma movimentação de estoque (entrada ou saída)."""
    __tablename__ = 'movimentacao'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    produto_id = db.Column(db.Integer, db.ForeignKey('produto.id'), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    tipo = db.Column(db.String(10), nullable=False)  # ENTRADA ou SAIDA
    quantidade = db.Column(db.Integer, nullable=False)
    data_hora = db.Column(db.DateTime, default=datetime.now)

    def __repr__(self):
        return f'<Movimentacao {self.tipo} - Produto ID: {self.produto_id} - Qtd: {self.quantidade}>'
