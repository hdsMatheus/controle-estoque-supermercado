# -*- coding: utf-8 -*-
"""Testes dos casos CT01 e CT02: Autenticação, perfis e proteção de rotas."""

from app.models.usuario import Usuario


def test_ct01_acesso_sem_login_redireciona(client):
    """
    CT01: Acessar rotas sem estar autenticado.
    Resultado esperado: Redireciona para login e não permite nenhuma leitura (RF03, RN01, RNF03).
    """
    rotas_protegidas = [
        '/produtos/lista',
        '/movimentacoes/registrar',
        '/movimentacoes/historico',
        '/fornecedores/lista',
        '/alertas/lista',
        '/relatorios/',
        '/admin/usuarios'
    ]

    for rota in rotas_protegidas:
        response = client.get(rota, follow_redirects=False)
        assert response.status_code in (301, 302), f'Rota {rota} deveria redirecionar para login'
        assert '/auth/login' in response.headers['Location']


def test_ct02_login_senha_errada_e_depois_correta(client, usuario_dono, login_as):
    """
    CT02: Login com senha incorreta e depois com a correta.
    Resultado esperado: Primeiro acesso negado, segundo libera o perfil (RF03).
    """
    # 1. Tentativa com senha errada
    resp_erro = client.post('/auth/login', data={
        'login': 'dono',
        'senha': 'senha_errada_123'
    }, follow_redirects=True)
    assert resp_erro.status_code == 200
    assert 'Login ou senha inválidos' in resp_erro.get_data(as_text=True)

    # 2. Tentativa com senha correta
    resp_sucesso = login_as('dono', 'senha123')
    assert resp_sucesso.status_code == 200
    conteudo = resp_sucesso.get_data(as_text=True)
    assert 'Bem-vindo' in conteudo or 'Dono' in conteudo
    assert '<h1>Produtos</h1>' in conteudo


def test_registro_primeiro_usuario_como_dono(client):
    """Verifica que o primeiro usuário cadastrado torna-se automaticamente DONO."""
    resp = client.post('/auth/registro', data={
        'nome': 'Proprietário Inicial',
        'login': 'proprietario',
        'email': 'proprietario@mercado.com',
        'senha': 'senha_segura_123',
        'confirmar_senha': 'senha_segura_123',
        'consentimento': 'on'
    }, follow_redirects=True)

    assert resp.status_code == 200
    user = Usuario.query.filter_by(login='proprietario').first()
    assert user is not None
    assert user.perfil == 'DONO'


def test_registro_fechado_apos_primeiro_usuario(client, usuario_dono):
    """Após haver usuário no banco, a rota de auto-registro público é bloqueada."""
    resp = client.get('/auth/registro', follow_redirects=True)
    assert resp.status_code == 200
    conteudo = resp.get_data(as_text=True)
    assert 'Registro fechado' in conteudo or 'Acesso ao Sistema' in conteudo


def test_criar_conta_pela_tela_de_login_vira_funcionario(client, usuario_dono, app):
    """Conta criada pelo link da tela de login nasce como FUNCIONARIO, nunca como dono."""
    resp = client.post('/auth/criar-conta', data={
        'nome': 'Maria Nova',
        'login': 'maria',
        'email': 'maria@supermercado.com',
        'senha': 'segredo1',
        'confirmar_senha': 'segredo1',
        'consentimento': 'on',
        'perfil': 'DONO',  # campo extra deve ser ignorado
    }, follow_redirects=True)
    assert resp.status_code == 200

    with app.app_context():
        maria = Usuario.query.filter_by(login='maria').first()
        assert maria is not None
        assert maria.perfil == 'FUNCIONARIO'


def test_criar_conta_recusa_login_repetido(client, usuario_dono, app):
    resp = client.post('/auth/criar-conta', data={
        'nome': 'Outro Dono', 'login': 'dono', 'email': 'x@x.com',
        'senha': 'segredo1', 'confirmar_senha': 'segredo1', 'consentimento': 'on',
    }, follow_redirects=True)
    assert 'já está em uso' in resp.get_data(as_text=True)
    with app.app_context():
        assert Usuario.query.filter_by(login='dono').count() == 1


def test_esqueci_senha_nao_troca_a_senha_sozinho(client, usuario_funcionario, app):
    """Pedir senha nova só abre um pedido; a senha antiga continua valendo até o dono trocar."""
    from app.models.pedido_senha import PedidoSenha

    for _ in range(2):  # pedir duas vezes não duplica o pedido
        resp = client.post('/auth/esqueci-senha', data={'login': usuario_funcionario.login},
                           follow_redirects=True)
        assert 'Pedido enviado' in resp.get_data(as_text=True)

    # Login inexistente recebe a mesma resposta
    resp = client.post('/auth/esqueci-senha', data={'login': 'ninguem'}, follow_redirects=True)
    assert 'Pedido enviado' in resp.get_data(as_text=True)

    with app.app_context():
        assert PedidoSenha.abertos().count() == 1
        u = Usuario.query.get(usuario_funcionario.id)
        assert u.check_password('senha123')


def test_dono_redefine_senha_e_fecha_pedido(client, usuario_dono, usuario_funcionario, login_as, app):
    from app.models.pedido_senha import PedidoSenha

    client.post('/auth/esqueci-senha', data={'login': usuario_funcionario.login})
    login_as('dono', 'senha123')

    resp = client.post(f'/admin/redefinir-senha/{usuario_funcionario.id}', data={
        'senha': 'novasenha9', 'confirmar_senha': 'novasenha9',
    }, follow_redirects=True)
    assert resp.status_code == 200

    with app.app_context():
        u = Usuario.query.get(usuario_funcionario.id)
        assert u.check_password('novasenha9')
        assert PedidoSenha.abertos().count() == 0


def test_funcionario_nao_redefine_senha_de_ninguem(client, usuario_dono, usuario_funcionario, login_as):
    login_as(usuario_funcionario.login, 'senha123')
    resp = client.post(f'/admin/redefinir-senha/{usuario_dono.id}', data={
        'senha': 'invadido1', 'confirmar_senha': 'invadido1',
    })
    assert resp.status_code == 403
