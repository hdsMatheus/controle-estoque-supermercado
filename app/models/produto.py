# Modelo de Produto do sistema de controle de estoque
from datetime import datetime, date
from app import db


# Tabela de associação entre fornecedores e produtos (muitos-para-muitos)
fornecedor_produto = db.Table(
    'fornecedor_produto',
    db.Column('fornecedor_id', db.Integer, db.ForeignKey('fornecedor.id'), primary_key=True),
    db.Column('produto_id', db.Integer, db.ForeignKey('produto.id'), primary_key=True)
)


class Produto(db.Model):
    """Modelo que representa um produto no estoque."""
    __tablename__ = 'produto'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    codigo_barras = db.Column(db.String(50), unique=True, nullable=False)
    nome = db.Column(db.String(200), nullable=False)
    foto_path = db.Column(db.String(300), nullable=True)
    qtd_estoque = db.Column(db.Integer, default=0)
    qtd_prateleira = db.Column(db.Integer, default=0)
    preco_custo = db.Column(db.Float, nullable=False)
    preco_venda = db.Column(db.Float, nullable=False)
    validade = db.Column(db.Date, nullable=False)
    qtd_minima = db.Column(db.Integer, default=0)
    dias_antecedencia = db.Column(db.Integer, default=7)
    # Produto excluído que tem histórico: some do sistema, mas o histórico continua (RN05)
    ativo = db.Column(db.Boolean, nullable=False, default=True, server_default='1')
    criado_em = db.Column(db.DateTime, default=datetime.now)
    atualizado_em = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

    # Relacionamentos
    fornecedores = db.relationship(
        'Fornecedor',
        secondary=fornecedor_produto,
        back_populates='produtos',
        lazy='dynamic'
    )
    movimentacoes = db.relationship('Movimentacao', backref='produto', lazy='dynamic')
    alertas = db.relationship('Alerta', backref='produto', lazy='dynamic')

    @classmethod
    def ativos(cls):
        """Produtos que não foram excluídos."""
        return cls.query.filter(cls.ativo.is_(True))

    @property
    def estoque_total(self):
        """Retorna o estoque total (estoque + prateleira)."""
        return (self.qtd_estoque or 0) + (self.qtd_prateleira or 0)

    @property
    def dias_para_vencer(self):
        """Dias até a validade (negativo se já venceu)."""
        if not self.validade:
            return None
        return (self.validade - date.today()).days

    @property
    def proximo_validade(self):
        """Verifica se o produto está próximo da data de validade."""
        if not self.validade:
            return False
        return self.dias_para_vencer <= self.dias_antecedencia

    @property
    def estoque_baixo(self):
        """Verifica se o estoque total está abaixo ou igual ao mínimo."""
        return self.estoque_total <= self.qtd_minima

    @property
    def em_alerta(self):
        """Verifica se o produto está em situação de alerta (validade ou estoque)."""
        return self.proximo_validade or self.estoque_baixo

    def __repr__(self):
        return f'<Produto {self.nome} (Cód: {self.codigo_barras})>'
