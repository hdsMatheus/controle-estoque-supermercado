# -*- coding: utf-8 -*-
"""Serviço de conformidade com a LGPD - gestão de consentimentos e exclusão de dados."""

import uuid
import hashlib
from datetime import datetime
from app import db
from app.models.usuario import Usuario
from app.models.consentimento import Consentimento
from app.models.auditoria import Auditoria


def registrar_consentimento(usuario_id, tipo, detalhes):
    """
    Registra um novo consentimento do usuário no banco de dados.

    Args:
        usuario_id: ID do usuário que deu o consentimento.
        tipo: Tipo do consentimento (ex: 'USO_DADOS', 'REGISTRO').
        detalhes: Descrição detalhada do consentimento.
    """
    consentimento = Consentimento(
        usuario_id=usuario_id,
        tipo=tipo,
        detalhes=detalhes
    )
    db.session.add(consentimento)
    db.session.commit()


def excluir_dados_pessoais(usuario_id):
    """
    Exclui os dados pessoais de um usuário conforme a LGPD.

    1. Gera um código anônimo baseado em hash.
    2. Atualiza registros de auditoria para anonimizar o usuário.
    3. Remove registros de consentimento anteriores.
    4. Anonimiza os dados do usuário.
    5. Registra um novo consentimento documentando a exclusão.

    Args:
        usuario_id: ID do usuário cujos dados serão excluídos.
    """
    usuario = Usuario.query.get_or_404(usuario_id)

    # Gerar código anônimo único
    codigo_unico = str(uuid.uuid4())
    codigo_anonimo = hashlib.sha256(
        f'{usuario_id}_{codigo_unico}'.encode()
    ).hexdigest()[:20]

    # Atualizar registros de auditoria - anonimizar
    auditorias = Auditoria.query.filter_by(usuario_id=usuario_id).all()
    for auditoria in auditorias:
        auditoria.codigo_anonimo = codigo_anonimo
        auditoria.usuario_id = None

    # Remover consentimentos anteriores
    Consentimento.query.filter_by(usuario_id=usuario_id).delete()

    # Anonimizar dados do usuário
    usuario.nome = '[REMOVIDO]'
    usuario.login = f'removido_{uuid.uuid4().hex[:12]}'
    usuario.senha_hash = ''
    usuario.email = ''
    usuario.ativo = False

    # Documentar a exclusão com novo consentimento
    consentimento_exclusao = Consentimento(
        usuario_id=usuario.id,
        tipo='EXCLUSAO_DADOS',
        detalhes=f'Dados pessoais excluídos em {datetime.now().strftime("%d/%m/%Y %H:%M")}. '
                 f'Código anônimo: {codigo_anonimo}'
    )
    db.session.add(consentimento_exclusao)

    db.session.commit()
