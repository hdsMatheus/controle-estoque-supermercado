# -*- coding: utf-8 -*-
"""Redefinição de senha por link enviado ao e-mail do usuário (RF10)."""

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


def enviar_link_redefinicao(usuario):
    """Envia o link por e-mail. Devolve True se o e-mail saiu."""
    if not usuario.email or not email_configurado():
        return False
    from flask_mail import Message
    from app import mail

    link = url_for('auth.redefinir_senha', token=gerar_token(usuario), _external=True)
    corpo = (
        f'Olá, {usuario.nome}.\n\n'
        'Recebemos um pedido para trocar a sua senha do Controle de Estoque.\n'
        f'Para criar uma senha nova, abra o link abaixo (ele vale por 1 hora e só funciona uma vez):\n\n'
        f'{link}\n\n'
        'Se não foi você, ignore este e-mail: a sua senha continua a mesma.\n\n'
        'Supermercados BH - Controle de Estoque'
    )
    try:
        mail.send(Message(
            subject='Redefinir a sua senha - Controle de Estoque',
            sender=current_app.config.get('MAIL_DEFAULT_SENDER') or current_app.config.get('MAIL_USERNAME'),
            recipients=[usuario.email],
            body=corpo,
        ))
        return True
    except Exception as erro:  # SMTP fora do ar, senha de app errada etc.
        current_app.logger.error('Falha ao enviar link de senha para o usuário %s: %s', usuario.id, erro)
        return False
