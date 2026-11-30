# -*- coding: utf-8 -*-
"""Rotas de relatórios gerenciais (mais vendidos, parados e perdas por validade)."""

from datetime import date, timedelta, datetime
from flask import Blueprint, render_template, request
from app.utils.decorators import gerente_required
from app.services.relatorio_service import (
    produtos_mais_vendidos,
    produtos_parados,
    relatorio_perdas
)

relatorios_bp = Blueprint('relatorios', __name__, url_prefix='/relatorios')


def _obter_datas(request_args):
    """Auxiliar para extrair ou definir intervalo de datas padrão (últimos 30 dias)."""
    hoje = date.today()
    padrao_inicio = hoje - timedelta(days=30)

    data_ini_str = request_args.get('data_inicio', '').strip()
    data_fim_str = request_args.get('data_fim', '').strip()

    try:
        data_inicio = datetime.strptime(data_ini_str, '%Y-%m-%d').date() if data_ini_str else padrao_inicio
    except ValueError:
        data_inicio = padrao_inicio

    try:
        data_fim = datetime.strptime(data_fim_str, '%Y-%m-%d').date() if data_fim_str else hoje
    except ValueError:
        data_fim = hoje

    return data_inicio, data_fim


@relatorios_bp.route('/')
@gerente_required
def index():
    """Painel principal com visão geral dos relatórios disponíveis."""
    return render_template('relatorios/index.html')


@relatorios_bp.route('/mais-vendidos')
@gerente_required
def mais_vendidos():
    """Relatório dos produtos mais vendidos no período selecionado."""
    data_inicio, data_fim = _obter_datas(request.args)
    resultados = produtos_mais_vendidos(data_inicio, data_fim)

    return render_template(
        'relatorios/mais_vendidos.html',
        resultados=resultados,
        data_inicio=data_inicio.strftime('%Y-%m-%d'),
        data_fim=data_fim.strftime('%Y-%m-%d')
    )


@relatorios_bp.route('/parados')
@gerente_required
def parados():
    """Relatório de produtos sem saídas registradas no período selecionado."""
    data_inicio, data_fim = _obter_datas(request.args)
    produtos = produtos_parados(data_inicio, data_fim)

    return render_template(
        'relatorios/parados.html',
        produtos=produtos,
        data_inicio=data_inicio.strftime('%Y-%m-%d'),
        data_fim=data_fim.strftime('%Y-%m-%d')
    )


@relatorios_bp.route('/perdas')
@gerente_required
def perdas():
    """Relatório de perdas por produtos vencidos no período."""
    data_inicio, data_fim = _obter_datas(request.args)
    produtos = relatorio_perdas(data_inicio, data_fim)

    valor_total_perda = sum(p.get('perda_estimada', 0.0) for p in produtos)

    return render_template(
        'relatorios/perdas.html',
        produtos=produtos,
        valor_total_perda=valor_total_perda,
        data_inicio=data_inicio.strftime('%Y-%m-%d'),
        data_fim=data_fim.strftime('%Y-%m-%d')
    )
