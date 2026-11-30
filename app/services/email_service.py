# -*- coding: utf-8 -*-
"""
Envio de e-mail: pela API HTTPS do Brevo (na nuvem) ou por SMTP (no computador).

Motivo: o plano gratuito do Render bloqueia a saída SMTP (portas 587 e 465 dão
"timed out" e não há rota IPv6). A API do Brevo usa HTTPS (porta 443), que passa.
Sem BREVO_API_KEY, cai no SMTP com limite de 20 s por tentativa, IPv4 primeiro e a
porta 465 como reserva.
"""
import json
import smtplib
import socket
import ssl
import urllib.error
import urllib.request

from flask import current_app

TEMPO_LIMITE = 20  # segundos por tentativa
URL_BREVO = 'https://api.brevo.com/v3/smtp/email'


def email_configurado():
    """Há algum jeito de mandar e-mail: chave do Brevo ou usuário SMTP."""
    cfg = current_app.config
    return bool(cfg.get('BREVO_API_KEY') or (cfg.get('MAIL_SERVER') and cfg.get('MAIL_USERNAME')))


def remetente_padrao():
    cfg = current_app.config
    return cfg.get('MAIL_DEFAULT_SENDER') or cfg.get('MAIL_USERNAME')


def enviar_email(mensagem):
    """Envia uma flask_mail.Message. Levanta exceção com o motivo se não conseguir."""
    from app import mail

    app = current_app
    # Nos testes o Flask-Mail só "grava" a mensagem, sem rede
    if app.testing or app.config.get('MAIL_SUPPRESS_SEND'):
        mail.send(mensagem)
        return
    if app.config.get('BREVO_API_KEY'):
        _enviar_brevo(mensagem, app.config)
    else:
        _enviar_smtp(mensagem, app.config)


def _enviar_brevo(mensagem, cfg):
    remetente = mensagem.sender if isinstance(mensagem.sender, str) else mensagem.sender[1]
    corpo = {
        'sender': {'email': remetente, 'name': 'Controle de Estoque - Supermercados BH'},
        'to': [{'email': e} for e in sorted(mensagem.send_to)],
        'subject': mensagem.subject,
        'textContent': mensagem.body,
    }
    pedido = urllib.request.Request(
        URL_BREVO, data=json.dumps(corpo).encode('utf-8'), method='POST',
        headers={'api-key': cfg['BREVO_API_KEY'].strip(), 'Content-Type': 'application/json',
                 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
            if resposta.status >= 300:
                raise ConnectionError(f'Brevo respondeu {resposta.status}')
    except urllib.error.HTTPError as erro:  # chave errada, remetente não confirmado etc.
        detalhe = erro.read().decode('utf-8', 'replace')[:400]
        raise ConnectionError(f'Brevo recusou ({erro.code}): {detalhe}') from None


def _enderecos(servidor, porta):
    """IPs do servidor, IPv4 primeiro."""
    infos = socket.getaddrinfo(servidor, porta, type=socket.SOCK_STREAM)
    ipv4 = [i[4][0] for i in infos if i[0] == socket.AF_INET]
    ipv6 = [i[4][0] for i in infos if i[0] == socket.AF_INET6]
    return list(dict.fromkeys(ipv4 + ipv6))


def _enviar_smtp(mensagem, cfg):
    servidor = cfg.get('MAIL_SERVER') or 'smtp.gmail.com'
    usuario = cfg.get('MAIL_USERNAME')
    senha = (cfg.get('MAIL_PASSWORD') or '').replace(' ', '')  # senha de app pode vir com espaços
    porta_padrao = int(cfg.get('MAIL_PORT') or 587)

    tentativas = [(porta_padrao, porta_padrao == 465)]
    if porta_padrao != 465:
        tentativas.append((465, True))

    remetente = mensagem.sender if isinstance(mensagem.sender, str) else mensagem.sender[1]
    erros = []
    for porta, ssl_direto in tentativas:
        try:
            ips = _enderecos(servidor, porta)
        except OSError as erro:
            erros.append(f'DNS {servidor}: {erro}')
            continue
        for ip in ips:
            try:
                contexto = ssl.create_default_context()
                conexao = (smtplib.SMTP_SSL(timeout=TEMPO_LIMITE, context=contexto) if ssl_direto
                           else smtplib.SMTP(timeout=TEMPO_LIMITE))
                conexao._host = servidor  # o certificado é conferido pelo nome, não pelo IP
                conexao.connect(ip, porta)
                with conexao:
                    conexao.ehlo()
                    if not ssl_direto:
                        conexao.starttls(context=contexto)
                        conexao.ehlo()
                    if usuario and senha:
                        conexao.login(usuario, senha)
                    conexao.sendmail(remetente, list(mensagem.send_to), mensagem.as_bytes())
                return
            except (OSError, smtplib.SMTPException) as erro:
                erros.append(f'{ip}:{porta} {type(erro).__name__}: {erro}')
    raise ConnectionError('Não foi possível enviar o e-mail. ' + ' | '.join(erros)[:900])
