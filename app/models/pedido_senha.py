# Pedido de redefinição de senha feito na tela "Esqueci minha senha"
from datetime import datetime
from app import db


class PedidoSenha(db.Model):
    """Fica em aberto até o dono definir uma senha nova para o usuário."""
    __tablename__ = 'pedido_senha'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    criado_em = db.Column(db.DateTime, default=datetime.now)
    atendido_em = db.Column(db.DateTime, nullable=True)

    usuario = db.relationship('Usuario', backref=db.backref('pedidos_senha', lazy='dynamic'))

    @classmethod
    def abertos(cls):
        return cls.query.filter(cls.atendido_em.is_(None))

    def __repr__(self):
        return f'<PedidoSenha usuario={self.usuario_id} aberto={self.atendido_em is None}>'
