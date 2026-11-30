# -*- coding: utf-8 -*-
"""CT18: redefinição de senha por link enviado ao e-mail (RF10)."""
import re

import pytest

from app import mail
from app.models.pedido_senha import PedidoSenha
from app.models.usuario import Usuario
from app.services import senha_service


@pytest.fixture
def com_email(app):
    """Simula o SMTP configurado; em teste o Flask-Mail não envia nada de verdade."""
    app.config['MAIL_USERNAME'] = 'loja@supermercadosbh.com.br'
    return app


def _link_do_email(mensagem):
    return re.search(r'http://localhost(/auth/redefinir/\S+)', mensagem.body).group(1)


def test_ct18_link_por_email_troca_a_senha_uma_vez(client, usuario_funcionario, com_email, app):
    with mail.record_messages() as enviados:
        resp = client.post('/auth/esqueci-senha', data={'login': 'FUNCIONARIO@supermercado.com'},
                           follow_redirects=True)
    assert 'enviamos um link' in resp.get_data(as_text=True)
    assert len(enviados) == 1 and enviados[0].recipients == ['funcionario@supermercado.com']
    link = _link_do_email(enviados[0])

    assert client.get(link).status_code == 200
    resp = client.post(link, data={'senha': 'novaSenha9', 'confirmar_senha': 'novaSenha9'},
                       follow_redirects=True)
    assert 'Senha trocada' in resp.get_data(as_text=True)

    u = Usuario.query.get(usuario_funcionario.id)
    assert u.check_password('novaSenha9') and not u.check_password('senha123')
    assert PedidoSenha.query.count() == 0  # com e-mail, o dono não precisa intervir

    # O mesmo link não serve duas vezes
    resp = client.get(link, follow_redirects=True)
    assert 'inválido, já foi usado' in resp.get_data(as_text=True)


def test_ct18_usuario_inexistente_recebe_a_mesma_resposta(client, usuario_funcionario, com_email):
    with mail.record_messages() as enviados:
        resp = client.post('/auth/esqueci-senha', data={'login': 'ninguem'}, follow_redirects=True)
    assert 'enviamos um link' in resp.get_data(as_text=True)
    assert enviados == []


def test_ct18_link_expirado_ou_alterado_e_recusado(client, usuario_funcionario, com_email, monkeypatch, app):
    token = senha_service.gerar_token(usuario_funcionario)

    resp = client.get(f'/auth/redefinir/{token}x', follow_redirects=True)
    assert 'inválido' in resp.get_data(as_text=True)

    monkeypatch.setattr(senha_service, 'VALIDADE_LINK_SEGUNDOS', -1)
    resp = client.post(f'/auth/redefinir/{token}', data={'senha': 'outra123', 'confirmar_senha': 'outra123'},
                       follow_redirects=True)
    assert 'passou de 1 hora' in resp.get_data(as_text=True)
    assert Usuario.query.get(usuario_funcionario.id).check_password('senha123')


def test_ct18_senha_curta_ou_diferente_e_recusada(client, usuario_funcionario, com_email):
    link = f'/auth/redefinir/{senha_service.gerar_token(usuario_funcionario)}'
    assert 'pelo menos 6' in client.post(link, data={'senha': '123', 'confirmar_senha': '123'}).get_data(as_text=True)
    assert 'não conferem' in client.post(link, data={'senha': 'abcdef1', 'confirmar_senha': 'abcdef2'}).get_data(as_text=True)
    assert Usuario.query.get(usuario_funcionario.id).check_password('senha123')


def test_ct18_falha_no_envio_vira_pedido_para_o_dono(client, usuario_funcionario, com_email, monkeypatch):
    def smtp_fora_do_ar(_mensagem):
        raise ConnectionError('SMTP fora do ar')
    monkeypatch.setattr(mail, 'send', smtp_fora_do_ar)

    client.post('/auth/esqueci-senha', data={'login': usuario_funcionario.login})
    assert PedidoSenha.abertos().filter_by(usuario_id=usuario_funcionario.id).count() == 1


def test_ct18_pagina_nao_espera_o_gmail(client, usuario_funcionario, com_email, monkeypatch, app):
    """Com o Gmail lento, a tela responde na hora e o e-mail sai em segundo plano."""
    import threading
    import time

    liberar = threading.Event()
    entregues = []

    def gmail_lento(mensagem):
        liberar.wait(5)
        entregues.append(mensagem.recipients)
    monkeypatch.setattr(mail, 'send', gmail_lento)
    app.config['EMAIL_EM_SEGUNDO_PLANO'] = True

    antes = set(threading.enumerate())
    inicio = time.perf_counter()
    resp = client.post('/auth/esqueci-senha', data={'login': usuario_funcionario.login})
    assert resp.status_code == 302 and time.perf_counter() - inicio < 1

    liberar.set()
    for t in set(threading.enumerate()) - antes:
        t.join(5)
    assert entregues == [['funcionario@supermercado.com']]
