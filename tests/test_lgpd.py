# -*- coding: utf-8 -*-
"""Testes dos casos CT12 e RNF05: Conformidade com a LGPD e segurança de senhas."""

from app import db
from app.models.usuario import Usuario
from app.models.auditoria import Auditoria
from app.services.lgpd_service import excluir_dados_pessoais


def test_ct12_exclusao_dados_lgpd_anonimizacao(app, usuario_funcionario):
    """
    CT12: Funcionário desligado pede a exclusão de seus dados.
    Resultado esperado: Nome, login e senha apagados/anonimizados; registros de auditoria
    preservados com código anônimo (RF09, RNF09).
    """
    with app.app_context():
        # 1. Criar um registro de auditoria ligado a este funcionário antes da exclusão
        reg_auditoria = Auditoria(
            usuario_id=usuario_funcionario.id,
            acao='CONSULTA_ESTOQUE',
            entidade='Produto',
            detalhes='Consulta efetuada pelo colaborador.'
        )
        db.session.add(reg_auditoria)
        db.session.commit()
        auditoria_id = reg_auditoria.id

        # 2. Executar o procedimento de exclusão LGPD
        excluir_dados_pessoais(usuario_funcionario.id)

        # 3. Conferir o usuário anonimizado
        user_anonimo = Usuario.query.get(usuario_funcionario.id)
        assert user_anonimo.nome == '[REMOVIDO]'
        assert user_anonimo.senha_hash == ''
        assert user_anonimo.email == ''
        assert user_anonimo.ativo is False
        assert user_anonimo.login.startswith('removido_')

        # 4. Conferir que o registro de auditoria NÃO foi apagado, mas perdeu o vínculo pessoal
        auditoria_pos = Auditoria.query.get(auditoria_id)
        assert auditoria_pos is not None
        assert auditoria_pos.usuario_id is None
        assert auditoria_pos.codigo_anonimo is not None
        assert len(auditoria_pos.codigo_anonimo) > 0


def test_rnf05_senhas_guardadas_apenas_como_hash(app, usuario_dono):
    """
    RNF05: As senhas são guardadas apenas como hash no banco de dados.
    Resultado esperado: Nenhuma senha em texto puro no banco.
    """
    with app.app_context():
        user = Usuario.query.get(usuario_dono.id)
        assert user.senha_hash != 'senha123'
        assert user.senha_hash.startswith(('scrypt:', 'pbkdf2:'))
        assert user.check_password('senha123') is True
        assert user.check_password('senha_errada') is False
