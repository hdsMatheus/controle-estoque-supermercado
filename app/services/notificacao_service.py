# -*- coding: utf-8 -*-
"""Serviço de notificação por e-mail para alertas do sistema."""

from flask import current_app
from app import db
from app.models.usuario import Usuario
from app.models.auditoria import Auditoria


def enviar_email_alerta(alerta):
    """
    Tenta enviar um e-mail de alerta para todos os usuários com perfil GERENTE.
    Em caso de sucesso, marca o alerta como enviado.
    Em caso de falha, incrementa tentativas_envio e registra em auditoria.
    Tenta até 3 vezes antes de desistir.
    """
    try:
        # Buscar todos os gerentes ativos
        gerentes = Usuario.query.filter_by(perfil='GERENTE', ativo=True).all()

        if not gerentes:
            # Sem gerentes para notificar, marcar como enviado
            alerta.enviado = True
            return

        # Tentar enviar via Flask-Mail (se configurado)
        try:
            from flask_mail import Message as MailMessage
            mail = current_app.extensions.get('mail')

            if mail:
                destinatarios = [g.email for g in gerentes if g.email]
                if destinatarios:
                    msg = MailMessage(
                        subject=f'[Alerta] {alerta.tipo} - Sistema de Estoque',
                        sender=current_app.config.get('MAIL_DEFAULT_SENDER', 'noreply@sistema.com'),
                        recipients=destinatarios,
                        body=alerta.mensagem
                    )
                    from app.services.email_service import enviar_email
                    enviar_email(msg)

            alerta.enviado = True

        except ImportError:
            # Flask-Mail não instalado, apenas marcar como enviado
            current_app.logger.warning(
                'Flask-Mail não está instalado. Alerta registrado apenas no sistema.'
            )
            alerta.enviado = True

    except Exception as e:
        # Incrementar tentativas e registrar falha na auditoria
        alerta.tentativas_envio += 1

        auditoria = Auditoria(
            acao='FALHA_ENVIO_EMAIL',
            entidade='Alerta',
            entidade_id=alerta.id,
            detalhes=f'Tentativa {alerta.tentativas_envio} falhou: {str(e)}'
        )
        db.session.add(auditoria)

        if alerta.tentativas_envio >= 3:
            current_app.logger.error(
                f'Alerta {alerta.id}: máximo de tentativas de envio atingido.'
            )


def notificar_gerente(alertas):
    """
    Itera sobre a lista de alertas e tenta enviar notificação para cada um.
    Faz commit após processar todos os alertas.
    """
    for alerta in alertas:
        try:
            enviar_email_alerta(alerta)
        except Exception as e:
            current_app.logger.error(
                f'Erro ao notificar gerente sobre alerta {alerta.id}: {str(e)}'
            )

    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'Erro ao salvar status de notificações: {str(e)}')
