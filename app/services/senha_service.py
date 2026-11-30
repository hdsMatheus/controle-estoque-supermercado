# -*- coding: utf-8 -*-
"""Redefinição de senha por link enviado ao e-mail do usuário (RF10)."""

import threading

from flask import current_app, url_for
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

from app.models.usuario import Usuario

VALIDADE_LINK_SEGUNDOS = 60 * 60  # 1 hora
_SALT = 'redefinir-senha'


def _serializador():
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt=_SALT)


def _marca_da_senha(usuario):
    # Parte do hash atual: quando a senha muda, o link antigo deixa de valer (uso único).
    return (usuario.senha_hash or '')[-16:]


def gerar_token(usuario):
    return _serializador().dumps({'id': usuario.id, 's': _marca_da_senha(usuario)})


def usuario_do_token(token):
    """Devolve o usuário do link, ou None se o link for inválido, expirado ou já usado."""
    try:
        dados = _serializador().loads(token, max_age=VALIDADE_LINK_SEGUNDOS)
    except (SignatureExpired, BadSignature):
        return None
    usuario = Usuario.query.filter_by(id=dados.get('id'), ativo=True).first()
    if not usuario or dados.get('s') != _marca_da_senha(usuario):
        return None
    return usuario


def email_configurado():
    """O envio só é tentado quando há servidor SMTP com usuário definido."""
    cfg = current_app.config
    return bool(cfg.get('MAIL_SERVER') and cfg.get('MAIL_USERNAME'))


def abrir_pedido_para_dono(usuario):
    """Caminho sem e-mail: deixa um pedido em aberto que o dono atende em Administração > Usuários."""
    from app import db
    from app.models.pedido_senha import PedidoSenha
    from app.utils.helpers import registrar_auditoria

    if PedidoSenha.abertos().filter_by(usuario_id=usuario.id).first():
        return
    db.session.add(PedidoSenha(usuario_id=usuario.id))
    db.session.commit()
    registrar_auditoria(
        usuario_id=usuario.id,
        acao='PEDIDO_SENHA',
        entidade='Usuario',
        entidade_id=usuario.id,
        detalhes=f'Pedido de nova senha para o usuário {usuario.login}.'
    )


def _enviar(app, usuario_id, mensagem):
    """Manda o e-mail; se o SMTP falhar, o pedido vai para o dono."""
    from app.services.email_service import enviar_email
    from app.utils.helpers import registrar_auditoria

    with app.app_context():
        usuario = Usuario.query.get(usuario_id)
        try:
            enviar_email(mensagem)
        except Exception as erro:  # SMTP fora do ar, senha de app errada, demora demais etc.
            app.logger.error('Falha ao enviar link de senha para o usuário %s: %s', usuario_id, erro)
            registrar_auditoria(
                usuario_id=usuario.id,
                acao='FALHA_ENVIO_EMAIL',
                entidade='Usuario',
                entidade_id=usuario.id,
                detalhes=f'Link de senha para {usuario.login} não saiu: {erro}'[:1000]
            )
            abrir_pedido_para_dono(usuario)
            return
        registrar_auditoria(
            usuario_id=usuario.id,
            acao='LINK_SENHA_ENVIADO',
            entidade='Usuario',
            entidade_id=usuario.id,
            detalhes=f'Link de redefinição de senha enviado ao e-mail de {usuario.login}.'
        )


def enviar_link_redefinicao(usuario):
    """
    Monta o e-mail com o link e envia. Devolve False quando não há como mandar e-mail
    (aí quem chamou abre o pedido para o dono).

    Na nuvem o envio roda em segundo plano: o Gmail às vezes demora, e a página não
    pode ficar presa esperando. Nos testes ele é feito na hora, para poder conferir.
    """
    if not usuario.email or not email_configurado():
        return False
    from flask_mail import Message

    link = url_for('auth.redefinir_senha', token=gerar_token(usuario), _external=True)
    corpo = (
        f'Olá, {usuario.nome}.\n\n'
        'Recebemos um pedido para trocar a sua senha do Controle de Estoque.\n'
        f'Para criar uma senha nova, abra o link abaixo (ele vale por 1 hora e só funciona uma vez):\n\n'
        f'{link}\n\n'
        'Se não foi você, ignore este e-mail: a sua senha continua a mesma.\n\n'
        'Supermercados BH - Controle de Estoque'
    )
    mensagem = Message(
        subject='Redefinir a sua senha - Controle de Estoque',
        sender=current_app.config.get('MAIL_DEFAULT_SENDER') or current_app.config.get('MAIL_USERNAME'),
        recipients=[usuario.email],
        body=corpo,
    )
    app = current_app._get_current_object()
    if current_app.config.get('EMAIL_EM_SEGUNDO_PLANO', True):
        threading.Thread(target=_enviar, args=(app, usuario.id, mensagem), daemon=True).start()
    else:
        _enviar(app, usuario.id, mensagem)
    return True
