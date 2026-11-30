# -*- coding: utf-8 -*-
"""
Envio de e-mail por SMTP com limite de tempo e preferência por IPv4.

Motivo: na nuvem (Render) o servidor não tem rota IPv6, e o Flask-Mail não põe limite
de tempo na conexão. O resultado era "Network is unreachable" ou a página parada
esperando o Gmail. Aqui cada tentativa tem 20 s, o IPv4 vem primeiro e, se a porta
587 (STARTTLS) não responder, tenta a 465 (SSL).
"""
import smtplib
import socket
import ssl

from flask import current_app

TEMPO_LIMITE = 20  # segundos por tentativa


def enviar_email(mensagem):
    """Envia uma flask_mail.Message. Levanta exceção com o motivo se não conseguir."""
    from app import mail

    app = current_app
    # Nos testes o Flask-Mail só "grava" a mensagem, sem rede
    if app.testing or app.config.get('MAIL_SUPPRESS_SEND'):
        mail.send(mensagem)
        return
    _enviar_smtp(mensagem, app.config)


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
