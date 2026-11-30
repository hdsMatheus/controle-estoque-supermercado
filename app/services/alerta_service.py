# -*- coding: utf-8 -*-
"""Serviço de verificação e criação de alertas de validade e estoque mínimo."""

from datetime import date, datetime
from app import db
from app.models.produto import Produto
from app.models.alerta import Alerta
from app.services.notificacao_service import notificar_gerente


def verificar_validade_produtos():
    """
    Verifica todos os produtos com validade definida.
    Cria alertas do tipo VALIDADE para produtos que vencem dentro
    do período de dias_antecedencia.
    Evita duplicatas verificando alertas já criados no dia atual.
    """
    hoje = date.today()
    produtos = Produto.ativos().filter(Produto.validade.isnot(None)).all()
    alertas_criados = []

    for produto in produtos:
        dias_restantes = (produto.validade - hoje).days
        if dias_restantes <= produto.dias_antecedencia:
            # Verificar se já existe alerta idêntico criado hoje
            inicio_dia = datetime.combine(hoje, datetime.min.time())
            fim_dia = datetime.combine(hoje, datetime.max.time())
            alerta_existente = Alerta.query.filter(
                Alerta.produto_id == produto.id,
                Alerta.tipo == 'VALIDADE',
                Alerta.data_criacao >= inicio_dia,
                Alerta.data_criacao <= fim_dia
            ).first()

            if not alerta_existente:
                mensagem = f'Produto {produto.nome} vence em {dias_restantes} dias'
                if dias_restantes <= 0:
                    mensagem = f'Produto {produto.nome} já está vencido!'
                alerta = Alerta(
                    tipo='VALIDADE',
                    mensagem=mensagem,
                    produto_id=produto.id
                )
                db.session.add(alerta)
                alertas_criados.append(alerta)

    return alertas_criados


def verificar_estoque_minimo():
    """
    Verifica todos os produtos com qtd_minima > 0.
    Cria alertas do tipo ESTOQUE_MINIMO quando o estoque total
    (estoque + prateleira) é igual ou inferior ao mínimo.
    Evita duplicatas verificando alertas já criados no dia atual.
    """
    hoje = date.today()
    produtos = Produto.ativos().filter(Produto.qtd_minima > 0).all()
    alertas_criados = []

    for produto in produtos:
        total = produto.qtd_estoque + produto.qtd_prateleira
        if total <= produto.qtd_minima:
            # Verificar se já existe alerta idêntico criado hoje
            inicio_dia = datetime.combine(hoje, datetime.min.time())
            fim_dia = datetime.combine(hoje, datetime.max.time())
            alerta_existente = Alerta.query.filter(
                Alerta.produto_id == produto.id,
                Alerta.tipo == 'ESTOQUE_MINIMO',
                Alerta.data_criacao >= inicio_dia,
                Alerta.data_criacao <= fim_dia
            ).first()

            if not alerta_existente:
                mensagem = (
                    f'Produto {produto.nome} com estoque total de '
                    f'{total} (mínimo: {produto.qtd_minima})'
                )
                alerta = Alerta(
                    tipo='ESTOQUE_MINIMO',
                    mensagem=mensagem,
                    produto_id=produto.id
                )
                db.session.add(alerta)
                alertas_criados.append(alerta)

    return alertas_criados


def executar_verificacao_diaria():
    """
    Executa as duas verificações (validade e estoque mínimo),
    notifica gerentes e faz commit no banco de dados.
    """
    alertas_validade = verificar_validade_produtos()
    alertas_estoque = verificar_estoque_minimo()
    todos_alertas = alertas_validade + alertas_estoque

    # Commit dos alertas antes de notificar
    db.session.commit()

    # Notificar gerentes sobre os novos alertas
    if todos_alertas:
        notificar_gerente(todos_alertas)
