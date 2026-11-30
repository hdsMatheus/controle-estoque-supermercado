# Funções auxiliares do sistema de controle de estoque
import hashlib
from datetime import datetime
from app import db
from app.models.auditoria import Auditoria


def registrar_auditoria(usuario_id, acao, entidade, entidade_id=None, detalhes=None):
    """
    Registra uma ação na tabela de auditoria.

    Args:
        usuario_id: ID do usuário que realizou a ação (pode ser None)
        acao: Descrição da ação realizada (ex: 'CRIAR', 'EDITAR', 'LOGIN')
        entidade: Nome da entidade afetada (ex: 'Produto', 'Usuario')
        entidade_id: ID da entidade afetada (opcional)
        detalhes: Detalhes adicionais sobre a ação (opcional)
    """
    codigo_anonimo = gerar_codigo_anonimo(usuario_id) if usuario_id else None

    auditoria = Auditoria(
        usuario_id=usuario_id,
        codigo_anonimo=codigo_anonimo,
        acao=acao,
        entidade=entidade,
        entidade_id=entidade_id,
        detalhes=detalhes,
        data_hora=datetime.now()
    )
    db.session.add(auditoria)
    db.session.commit()


def allowed_file(filename):
    """
    Verifica se a extensão do arquivo é permitida para upload.

    Args:
        filename: Nome do arquivo a ser verificado

    Returns:
        True se a extensão é permitida, False caso contrário
    """
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def gerar_codigo_anonimo(usuario_id):
    """
    Gera um código anônimo a partir do ID do usuário para fins de LGPD.

    Args:
        usuario_id: ID do usuário

    Returns:
        String com hash SHA-256 do ID do usuário
    """
    if usuario_id is None:
        return None
    texto = f'usuario_{usuario_id}_anonimo'
    return hashlib.sha256(texto.encode('utf-8')).hexdigest()[:20]
