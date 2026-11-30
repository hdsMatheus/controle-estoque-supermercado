# -*- coding: utf-8 -*-
"""Testes dos casos CT05 e CT06: Movimentações em lote, regras de permissão e restrição de funcionário."""

from datetime import datetime

from app.models.movimentacao import Movimentacao
from app.models.produto import Produto


def test_ct05_funcionario_bloqueado_em_operacoes_restritas(client, usuario_funcionario, login_as, produto_teste):
    """
    CT05: Funcionário tenta registrar movimentação ou alterar dados restritos.
    Resultado esperado: Operação negada no servidor com 403 Forbidden (RN02, RN04, RNF04).
    """
    login_as('funcionario', 'senha123')

    # Tentativa 1: Registrar saída de mercadoria
    resp_mov = client.post('/movimentacoes/registrar', data={
        'codigo_barras': produto_teste.codigo_barras,
        'tipo': 'SAIDA',
        'quantidade': '1'
    })
    assert resp_mov.status_code == 403

    # Tentativa 2: Editar produto
    resp_edit = client.post(f'/produtos/editar/{produto_teste.id}', data={
        'codigo_barras': produto_teste.codigo_barras,
        'nome': 'Nome Alterado',
        'preco_venda': '99.99'
    })
    assert resp_edit.status_code == 403


def test_ct06_dono_registra_entrada_de_tres_unidades(client, usuario_dono, login_as, produto_teste):
    """
    CT06: Dono registra entrada de 3 unidades com uma leitura só.
    Resultado esperado: O estoque soma 3 e a movimentação guarda usuário, data e hora (RF04, UR02).
    """
    login_as('dono', 'senha123')
    estoque_inicial = produto_teste.qtd_estoque

    resp = client.post('/movimentacoes/registrar', data={
        'codigo_barras': produto_teste.codigo_barras,
        'tipo': 'ENTRADA',
        'quantidade': '3'
    }, follow_redirects=True)

    assert resp.status_code == 200

    # Verificar que o estoque no depósito somou 3
    p_atualizado = Produto.query.get(produto_teste.id)
    assert p_atualizado.qtd_estoque == estoque_inicial + 3

    # Verificar que a movimentação foi registrada com usuário, data e hora
    mov = Movimentacao.query.filter_by(produto_id=produto_teste.id, tipo='ENTRADA').order_by(Movimentacao.data_hora.desc()).first()
    assert mov is not None
    assert mov.quantidade == 3
    assert mov.usuario_id == usuario_dono.id
    assert mov.data_hora is not None


def test_movimentacao_guarda_hora_local(client, usuario_dono, login_as, produto_teste):
    """
    A movimentação guarda a hora do relógio local, e é essa hora que aparece no histórico (UR04).
    Achado na Aula 7: a hora era gravada em UTC e o histórico mostrava 3 horas a mais.
    """
    login_as('dono', 'senha123')
    antes = datetime.now().replace(microsecond=0)
    client.post('/movimentacoes/registrar', data={
        'codigo_barras': produto_teste.codigo_barras,
        'tipo': 'ENTRADA',
        'quantidade': '1'
    }, follow_redirects=True)
    depois = datetime.now()

    mov = Movimentacao.query.filter_by(produto_id=produto_teste.id).first()
    assert antes <= mov.data_hora <= depois

    historico = client.get('/movimentacoes/historico').get_data(as_text=True)
    assert mov.data_hora.strftime('%d/%m/%Y %H:%M') in historico


def test_dono_registra_saida_valida(client, usuario_dono, login_as, produto_teste):
    """Dono registra saída válida (venda) com desconto no saldo do depósito."""
    login_as('dono', 'senha123')
    estoque_inicial = produto_teste.qtd_estoque

    resp = client.post('/movimentacoes/registrar', data={
        'codigo_barras': produto_teste.codigo_barras,
        'tipo': 'SAIDA',
        'quantidade': '5'
    }, follow_redirects=True)

    assert resp.status_code == 200
    p = Produto.query.get(produto_teste.id)
    assert p.qtd_estoque == estoque_inicial - 5


def test_saida_recusada_quando_estoque_insuficiente(client, usuario_dono, login_as, produto_teste):
    """Tentativa de saída superior ao estoque disponível deve ser recusada."""
    login_as('dono', 'senha123')
    saldo_atual = produto_teste.qtd_estoque

    resp = client.post('/movimentacoes/registrar', data={
        'codigo_barras': produto_teste.codigo_barras,
        'tipo': 'SAIDA',
        'quantidade': str(saldo_atual + 50)
    }, follow_redirects=True)

    assert resp.status_code == 200
    assert 'Estoque insuficiente' in resp.get_data(as_text=True)
    p = Produto.query.get(produto_teste.id)
    assert p.qtd_estoque == saldo_atual
