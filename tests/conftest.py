# -*- coding: utf-8 -*-
"""Fixtures globais para os testes com pytest."""

import pytest
from datetime import date, timedelta
from werkzeug.security import generate_password_hash
from app import create_app, db
from app.models.usuario import Usuario
from app.models.produto import Produto


@pytest.fixture
def app():
    """Cria uma instância da aplicação configurada para testes."""
    aplicacao = create_app('testing')
    aplicacao.config['WTF_CSRF_ENABLED'] = False

    with aplicacao.app_context():
        db.create_all()
        yield aplicacao
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """Cliente de teste HTTP do Flask."""
    return app.test_client()


@pytest.fixture
def usuario_dono(app):
    """Cria e retorna um usuário DONO (administrador)."""
    with app.app_context():
        dono = Usuario(
            nome='Dono do Supermercado',
            login='dono',
            senha_hash=generate_password_hash('senha123'),
            perfil='DONO',
            email='dono@supermercado.com',
            ativo=True
        )
        db.session.add(dono)
        db.session.commit()
        return Usuario.query.get(dono.id)


@pytest.fixture
def usuario_gerente(app):
    """Cria e retorna um usuário GERENTE."""
    with app.app_context():
        gerente = Usuario(
            nome='Gerente de Operações',
            login='gerente',
            senha_hash=generate_password_hash('senha123'),
            perfil='GERENTE',
            email='gerente@supermercado.com',
            ativo=True
        )
        db.session.add(gerente)
        db.session.commit()
        return Usuario.query.get(gerente.id)


@pytest.fixture
def usuario_funcionario(app):
    """Cria e retorna um usuário FUNCIONARIO."""
    with app.app_context():
        funcionario = Usuario(
            nome='Operador Estoquista',
            login='funcionario',
            senha_hash=generate_password_hash('senha123'),
            perfil='FUNCIONARIO',
            email='funcionario@supermercado.com',
            ativo=True
        )
        db.session.add(funcionario)
        db.session.commit()
        return Usuario.query.get(funcionario.id)


@pytest.fixture
def produto_teste(app):
    """Cria e retorna um produto padrão para testes."""
    with app.app_context():
        produto = Produto(
            codigo_barras='7891234567890',
            nome='Arroz 5kg Tipo 1',
            qtd_estoque=30,
            qtd_prateleira=10,
            preco_custo=15.00,
            preco_venda=22.50,
            validade=date.today() + timedelta(days=60),
            qtd_minima=15,
            dias_antecedencia=7
        )
        db.session.add(produto)
        db.session.commit()
        return Produto.query.get(produto.id)


@pytest.fixture
def login_as(client):
    """Função utilitária para autenticar um usuário no client de teste."""
    def _login(login='dono', senha='senha123'):
        return client.post('/auth/login', data={
            'login': login,
            'senha': senha
        }, follow_redirects=True)
    return _login
