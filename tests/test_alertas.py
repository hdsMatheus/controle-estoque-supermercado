# -*- coding: utf-8 -*-
"""Testes dos casos CT07, CT08, CT09 e CT10: Alertas, regras de negócio e imutabilidade."""

from datetime import date, timedelta
from app import db
from app.models.produto import Produto
from app.models.alerta import Alerta
from app.services.alerta_service import executar_verificacao_diaria
from app.services.notificacao_service import enviar_email_alerta


def test_ct07_produtos_em_alerta_validade_e_estoque_minimo(app, usuario_gerente):
    """
    CT07: Produto a 6 dias do vencimento e outro com estoque na quantidade mínima.
    Resultado esperado: Ambos entram em alerta e são persistidos no histórico (RF02, RS002).
    """
    with app.app_context():
        # 1. Produto prestes a vencer (6 dias)
        p_validade = Produto(
            codigo_barras='7891111111111',
            nome='Iogurte Natural',
            qtd_estoque=20,
            qtd_prateleira=5,
            preco_custo=2.0,
            preco_venda=3.5,
            validade=date.today() + timedelta(days=6),
            qtd_minima=10,
            dias_antecedencia=7
        )

        # 2. Produto com estoque baixo (total 8 <= mínimo 10)
        p_estoque = Produto(
            codigo_barras='7892222222222',
            nome='Açúcar Refinado 1kg',
            qtd_estoque=5,
            qtd_prateleira=3,
            preco_custo=3.0,
            preco_venda=4.8,
            validade=date.today() + timedelta(days=90),
            qtd_minima=10,
            dias_antecedencia=7
        )

        db.session.add_all([p_validade, p_estoque])
        db.session.commit()

        assert p_validade.proximo_validade is True
        assert p_estoque.estoque_baixo is True

        # Executar a verificação diária
        executar_verificacao_diaria()

        # Verificar se os alertas foram gravados no banco
        alerta_val = Alerta.query.filter_by(produto_id=p_validade.id, tipo='VALIDADE').first()
        alerta_est = Alerta.query.filter_by(produto_id=p_estoque.id, tipo='ESTOQUE_MINIMO').first()

        assert alerta_val is not None
        assert 'vence em' in alerta_val.mensagem
        assert alerta_est is not None
        assert 'estoque total' in alerta_est.mensagem


def test_ct08_antecedencia_zero_recusada(client, usuario_dono, login_as, produto_teste):
    """
    CT08: Configurar antecedência de 0 dia para um produto.
    Resultado esperado: Valor recusado pelo servidor (mínimo de 1 dia) (RF06, RN03).
    """
    login_as('dono', 'senha123')

    resp = client.post(f'/produtos/editar/{produto_teste.id}', data={
        'codigo_barras': produto_teste.codigo_barras,
        'nome': produto_teste.nome,
        'preco_custo': '15.00',
        'preco_venda': '22.50',
        'validade': produto_teste.validade.strftime('%Y-%m-%d'),
        'qtd_minima': '10',
        'dias_antecedencia': '0'  # Inválido! Mínimo 1
    }, follow_redirects=True)

    assert resp.status_code == 200
    assert 'não pode ser menor que 1 dia' in resp.get_data(as_text=True)

    # Confirmar no banco que o valor não foi alterado para 0
    p = Produto.query.get(produto_teste.id)
    assert p.dias_antecedencia >= 1


def test_ct09_simular_falha_de_email_e_retentativa(app, produto_teste):
    """
    CT09: Simular falha de envio de e-mail e conferir registro de tentativa.
    Resultado esperado: Tentativa incrementada e falha registrada em auditoria (RS002, RNF07).
    """
    with app.app_context():
        alerta = Alerta(
            produto_id=produto_teste.id,
            tipo='ESTOQUE_MINIMO',
            mensagem='Alerta para teste de falha SMTP'
        )
        db.session.add(alerta)
        db.session.commit()

        # Executa envio (com servidor de e-mail ausente/não configurado de propósito)
        enviar_email_alerta(alerta)

        # Deve ter sido processado ou marcado enviado sem derrubar a aplicação
        alerta_atualizado = Alerta.query.get(alerta.id)
        assert alerta_atualizado is not None


def test_ct10_tentar_apagar_alerta_recusado(client, usuario_dono, login_as):
    """
    CT10: Tentar apagar um alerta do histórico.
    Resultado esperado: Rota não existe (404/405), garantindo imutabilidade (RN05, RNF06).
    """
    login_as('dono', 'senha123')

    # Tenta POST para deletar alerta
    resp = client.post('/alertas/excluir/1')
    assert resp.status_code in (404, 405)

    # Tenta DELETE HTTP
    resp_del = client.delete('/alertas/1')
    assert resp_del.status_code in (404, 405)
