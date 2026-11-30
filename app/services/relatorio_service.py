# -*- coding: utf-8 -*-
"""Serviço de geração de relatórios de vendas, produtos parados e perdas."""

from datetime import datetime, time
from sqlalchemy import func
from app import db
from app.models.produto import Produto
from app.models.movimentacao import Movimentacao


def produtos_mais_vendidos(data_inicio, data_fim):
    """
    Retorna os produtos mais vendidos no período, ordenados por quantidade
    vendida de forma decrescente.

    Args:
        data_inicio: data inicial do período (date)
        data_fim: data final do período (date)

    Returns:
        Lista de dicts com informações do produto e total_vendido.
    """
    inicio = datetime.combine(data_inicio, time.min)
    fim = datetime.combine(data_fim, time.max)

    resultados = (
        db.session.query(
            Produto.id,
            Produto.nome,
            Produto.codigo_barras,
            Produto.preco_venda,
            func.sum(Movimentacao.quantidade).label('total_vendido')
        )
        .join(Movimentacao, Movimentacao.produto_id == Produto.id)
        .filter(
            Movimentacao.tipo == 'SAIDA',
            Movimentacao.data_hora >= inicio,
            Movimentacao.data_hora <= fim
        )
        .group_by(Produto.id, Produto.nome, Produto.codigo_barras, Produto.preco_venda)
        .order_by(func.sum(Movimentacao.quantidade).desc())
        .all()
    )

    return [
        {
            'produto_id': r.id,
            'nome': r.nome,
            'codigo_barras': r.codigo_barras,
            'preco_venda': r.preco_venda,
            'total_vendido': r.total_vendido
        }
        for r in resultados
    ]


def produtos_parados(data_inicio, data_fim):
    """
    Retorna os produtos que NÃO tiveram nenhuma movimentação de saída
    no período informado.

    Args:
        data_inicio: data inicial do período (date)
        data_fim: data final do período (date)

    Returns:
        Lista de objetos Produto sem vendas no período.
    """
    inicio = datetime.combine(data_inicio, time.min)
    fim = datetime.combine(data_fim, time.max)

    # Subquery: IDs de produtos que tiveram saída no período
    subquery = (
        db.session.query(Movimentacao.produto_id)
        .filter(
            Movimentacao.tipo == 'SAIDA',
            Movimentacao.data_hora >= inicio,
            Movimentacao.data_hora <= fim
        )
        .distinct()
        .subquery()
    )

    # Produtos que NÃO estão na subquery
    produtos = (
        Produto.ativos()
        .filter(~Produto.id.in_(db.session.query(subquery.c.produto_id)))
        .order_by(Produto.nome)
        .all()
    )

    return produtos


def relatorio_perdas(data_inicio, data_fim):
    """
    Retorna os produtos que venceram dentro do período informado
    (validade >= data_inicio e validade < data_fim).

    Args:
        data_inicio: data inicial do período (date)
        data_fim: data final do período (date)

    Returns:
        Lista de dicts com informações do produto vencido.
    """
    produtos = (
        Produto.query
        .filter(
            Produto.validade.isnot(None),
            Produto.validade >= data_inicio,
            Produto.validade < data_fim
        )
        .order_by(Produto.validade)
        .all()
    )

    return [
        {
            'produto_id': p.id,
            'nome': p.nome,
            'codigo_barras': p.codigo_barras,
            'validade': p.validade,
            'qtd_estoque': p.qtd_estoque,
            'qtd_prateleira': p.qtd_prateleira,
            'preco_custo': p.preco_custo,
            'perda_estimada': p.preco_custo * (p.qtd_estoque + p.qtd_prateleira)
        }
        for p in produtos
    ]
