# Importação de todos os modelos para registro no SQLAlchemy
from app.models.usuario import Usuario
from app.models.produto import Produto, fornecedor_produto
from app.models.fornecedor import Fornecedor
from app.models.movimentacao import Movimentacao
from app.models.alerta import Alerta
from app.models.auditoria import Auditoria
from app.models.consentimento import Consentimento
from app.models.pedido_senha import PedidoSenha

__all__ = [
    'Usuario',
    'Produto',
    'fornecedor_produto',
    'Fornecedor',
    'Movimentacao',
    'Alerta',
    'Auditoria',
    'Consentimento',
    'PedidoSenha',
]
