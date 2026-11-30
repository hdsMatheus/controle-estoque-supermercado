# -*- coding: utf-8 -*-
"""Envio por SMTP: IPv4 primeiro, limite de tempo e porta 465 como reserva (problema visto no Render)."""
import socket

import pytest
from flask_mail import Message

from app.services import email_service

CFG = {'MAIL_SERVER': 'smtp.gmail.com', 'MAIL_PORT': 587,
       'MAIL_USERNAME': 'loja@gmail.com', 'MAIL_PASSWORD': 'abcd efgh ijkl mnop'}


class SMTPFalso:
    """Imita smtplib.SMTP / SMTP_SSL e anota o que aconteceu."""
    registro = []
    falhar_em = set()  # (ip, porta) que dão erro de rede

    def __init__(self, timeout=None, context=None):
        self.timeout = timeout
        self._host = ''

    def connect(self, ip, porta):
        SMTPFalso.registro.append(('connect', ip, porta, self._host, self.timeout))
        if (ip, porta) in SMTPFalso.falhar_em:
            raise OSError(101, 'Network is unreachable')

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def ehlo(self):
        pass

    def starttls(self, context=None):
        SMTPFalso.registro.append(('starttls', self._host))

    def login(self, usuario, senha):
        SMTPFalso.registro.append(('login', usuario, senha))

    def sendmail(self, de, para, corpo):
        SMTPFalso.registro.append(('sendmail', de, para))


@pytest.fixture
def smtp_falso(monkeypatch, app):
    SMTPFalso.registro = []
    SMTPFalso.falhar_em = set()
    monkeypatch.setattr(email_service.smtplib, 'SMTP', SMTPFalso)
    monkeypatch.setattr(email_service.smtplib, 'SMTP_SSL', SMTPFalso)

    def dns(servidor, porta, type=None):  # o Gmail responde com IPv6 e IPv4
        return [(socket.AF_INET6, type, 6, '', ('2607:f8b0::6d', porta, 0, 0)),
                (socket.AF_INET, type, 6, '', ('142.250.0.109', porta))]
    monkeypatch.setattr(email_service.socket, 'getaddrinfo', dns)
    return SMTPFalso


def _mensagem():
    return Message(subject='t', sender='loja@gmail.com', recipients=['cliente@gmail.com'], body='oi')


def test_ipv4_primeiro_com_limite_de_tempo_e_certificado_pelo_nome(smtp_falso):
    email_service._enviar_smtp(_mensagem(), CFG)
    primeira = smtp_falso.registro[0]
    assert primeira == ('connect', '142.250.0.109', 587, 'smtp.gmail.com', email_service.TEMPO_LIMITE)
    assert ('starttls', 'smtp.gmail.com') in smtp_falso.registro
    assert ('login', 'loja@gmail.com', 'abcdefghijklmnop') in smtp_falso.registro  # sem os espaços
    assert ('sendmail', 'loja@gmail.com', ['cliente@gmail.com']) in smtp_falso.registro


def test_porta_465_quando_a_587_nao_responde(smtp_falso):
    smtp_falso.falhar_em = {('142.250.0.109', 587), ('2607:f8b0::6d', 587)}
    email_service._enviar_smtp(_mensagem(), CFG)
    conexoes = [r for r in smtp_falso.registro if r[0] == 'connect']
    assert conexoes[-1][1:3] == ('142.250.0.109', 465)
    assert smtp_falso.registro[-1][0] == 'sendmail'


def test_sem_rede_nenhuma_explica_o_motivo(smtp_falso):
    smtp_falso.falhar_em = {(ip, p) for ip in ('142.250.0.109', '2607:f8b0::6d') for p in (587, 465)}
    with pytest.raises(ConnectionError, match='Network is unreachable'):
        email_service._enviar_smtp(_mensagem(), CFG)


def test_brevo_envia_pela_api_https(monkeypatch, app):
    """Com BREVO_API_KEY, o e-mail sai por HTTPS (porta 443), que o Render não bloqueia."""
    import json

    enviados = []

    class Resposta:
        status = 201

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def urlopen(pedido, timeout=None):
        enviados.append((pedido.full_url, pedido.get_header('Api-key'), json.loads(pedido.data), timeout))
        return Resposta()
    monkeypatch.setattr(email_service.urllib.request, 'urlopen', urlopen)

    email_service._enviar_brevo(_mensagem(), {'BREVO_API_KEY': ' chave-teste '})
    url, chave, corpo, timeout = enviados[0]
    assert url == 'https://api.brevo.com/v3/smtp/email' and chave == 'chave-teste'
    assert corpo['sender']['email'] == 'loja@gmail.com' and corpo['to'] == [{'email': 'cliente@gmail.com'}]
    assert corpo['subject'] == 't' and corpo['textContent'] == 'oi' and timeout == email_service.TEMPO_LIMITE


def test_brevo_recusado_explica_o_motivo(monkeypatch, app):
    import io
    import urllib.error

    def urlopen(pedido, timeout=None):
        raise urllib.error.HTTPError(pedido.full_url, 400, 'Bad Request', {},
                                     io.BytesIO(b'{"message":"sender not valid"}'))
    monkeypatch.setattr(email_service.urllib.request, 'urlopen', urlopen)
    with pytest.raises(ConnectionError, match='sender not valid'):
        email_service._enviar_brevo(_mensagem(), {'BREVO_API_KEY': 'x'})
