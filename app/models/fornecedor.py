# Modelo de Fornecedor do sistema de controle de estoque
from datetime import datetime
from app import db
from app.models.produto import fornecedor_produto


class Fornecedor(db.Model):
    """Modelo que representa um fornecedor de produtos."""
    __tablename__ = 'fornecedor'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nome = db.Column(db.String(200), nullable=False)
    contato = db.Column(db.String(200), nullable=False)
    criado_em = db.Column(db.DateTime, default=datetime.now)

    # Relacionamento muitos-para-muitos com Produto
    produtos = db.relationship(
        'Produto',
        secondary=fornecedor_produto,
        back_populates='fornecedores',
        lazy='dynamic'
    )

    def __repr__(self):
        return f'<Fornecedor {self.nome}>'
