# -*- coding: utf-8 -*-
"""Testes dos casos CT03 e CT04: Cadastro, identificação por código de barras e permissões."""

from datetime import date, timedelta
from app.models.produto import Produto


def test_ct03_escanear_codigo_nao_cadastrado_e_preencher_cadastro(client, usuario_dono, login_as):
    """
    CT03: Escanear/digitar código não cadastrado e preencher cadastro.
    Resultado esperado: Cadastro abre com o código preenchido e o produto é salvo (RF01, RS001).
    """
    login_as('dono', 'senha123')

    # 1. Usuário digita código novo na busca
    codigo_novo = '7899999888877'
    resp_busca = client.post('/produtos/buscar', data={
        'codigo_barras': codigo_novo
    }, follow_redirects=True)

    assert resp_busca.status_code == 200
    # Deve redirecionar para tela de cadastro com o código preenchido
    assert codigo_novo in resp_busca.get_data(as_text=True)

    # 2. Usuário submete o formulário de cadastro
    validade = (date.today() + timedelta(days=90)).strftime('%Y-%m-%d')
    resp_cad = client.post('/produtos/cadastro', data={
        'codigo_barras': codigo_novo,
        'nome': 'Leite Integral 1L',
        'qtd_estoque': '20',
        'qtd_prateleira': '10',
        'preco_custo': '3.50',
        'preco_venda': '5.20',
        'validade': validade,
        'qtd_minima': '10',
        'dias_antecedencia': '5'
    }, follow_redirects=True)

    assert resp_cad.status_code == 200
    p = Produto.query.filter_by(codigo_barras=codigo_novo).first()
    assert p is not None
    assert p.nome == 'Leite Integral 1L'
    assert p.estoque_total == 30


def test_ct04_escanear_codigo_ja_cadastrado_digitar_manual(client, usuario_dono, login_as, produto_teste):
    """
    CT04: Digitar código já cadastrado manualmente.
    Resultado esperado: Os dados aparecem e a digitação manual é aceita (RF01, RS001).
    """
    login_as('dono', 'senha123')

    resp = client.post('/produtos/buscar', data={
        'codigo_barras': produto_teste.codigo_barras
    }, follow_redirects=True)

    assert resp.status_code == 200
    conteudo = resp.get_data(as_text=True)
    assert produto_teste.nome in conteudo
    assert produto_teste.codigo_barras in conteudo


def test_funcionario_nao_pode_cadastrar_produto(client, usuario_funcionario, login_as):
    """Funcionário que tenta acessar tela de cadastro recebe 403 Forbidden."""
    login_as('funcionario', 'senha123')
    resp = client.get('/produtos/cadastro')
    assert resp.status_code == 403


def test_excluir_produto_sem_historico_apaga_do_banco(client, usuario_dono, produto_teste, login_as, app):
    from app.models.produto import Produto
    login_as('dono', 'senha123')
    resp = client.post(f'/produtos/excluir/{produto_teste.id}', follow_redirects=True)
    assert resp.status_code == 200
    with app.app_context():
        assert Produto.query.get(produto_teste.id) is None


def test_excluir_produto_com_historico_mantem_movimentacoes(client, usuario_dono, produto_teste, login_as, app):
    from app.models.produto import Produto
    from app.models.movimentacao import Movimentacao
    login_as('dono', 'senha123')
    client.post('/movimentacoes/registrar', data={
        'codigo_barras': produto_teste.codigo_barras, 'tipo': 'ENTRADA', 'quantidade': '2'})
    client.post(f'/produtos/excluir/{produto_teste.id}')

    with app.app_context():
        p = Produto.query.get(produto_teste.id)
        assert p is not None and p.ativo is False
        assert Movimentacao.query.filter_by(produto_id=p.id).count() == 1

    lista = client.get('/produtos/lista').get_data(as_text=True)
    assert f'/produtos/detalhe/{produto_teste.id}' not in lista
    assert client.get(f'/produtos/detalhe/{produto_teste.id}').status_code == 404


def test_cadastrar_codigo_de_produto_excluido_reativa(client, usuario_dono, produto_teste, login_as, app):
    from app.models.produto import Produto
    from app.models.movimentacao import Movimentacao
    login_as('dono', 'senha123')
    client.post('/movimentacoes/registrar', data={
        'codigo_barras': produto_teste.codigo_barras, 'tipo': 'ENTRADA', 'quantidade': '1'})
    client.post(f'/produtos/excluir/{produto_teste.id}')
    client.post('/produtos/cadastro', data={
        'codigo_barras': produto_teste.codigo_barras, 'nome': 'Nome Novo', 'validade': '2030-01-01',
        'qtd_estoque': '5', 'qtd_prateleira': '0', 'preco_custo': '1', 'preco_venda': '2',
        'qtd_minima': '1', 'dias_antecedencia': '7'})
    with app.app_context():
        p = Produto.query.filter_by(codigo_barras=produto_teste.codigo_barras).one()
        assert p.ativo and p.nome == 'Nome Novo' and p.id == produto_teste.id
        assert Movimentacao.query.filter_by(produto_id=p.id).count() == 1


def test_gerente_e_funcionario_nao_excluem_produto(client, usuario_gerente, usuario_funcionario, produto_teste, login_as):
    for login in ('gerente', 'funcionario'):
        login_as(login, 'senha123')
        assert client.post(f'/produtos/excluir/{produto_teste.id}').status_code == 403
        client.get('/auth/logout')


def test_leitura_pela_camera_disponivel_nas_telas_de_codigo(client, usuario_dono, login_as):
    """Os campos de código de barras levam o leitor da câmera, e a biblioteca é servida pelo próprio sistema."""
    login_as('dono', 'senha123')
    for rota, acao in (('/produtos/lista', 'enviar'),
                       ('/movimentacoes/registrar', 'quantidade'),
                       ('/produtos/cadastro', 'preencher')):
        html = client.get(rota).get_data(as_text=True)
        assert f'data-camera="{acao}"' in html, rota
        assert 'id="janela-camera"' in html
    assert client.get('/static/js/vendor/html5-qrcode.min.js').status_code == 200
