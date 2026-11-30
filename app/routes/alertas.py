# -*- coding: utf-8 -*-
"""Rotas de consulta e monitoramento de alertas de validade e estoque."""

from datetime import datetime, time
from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_required
from app.models.alerta import Alerta
from app.services.alerta_service import executar_verificacao_diaria

alertas_bp = Blueprint('alertas', __name__, url_prefix='/alertas')


@alertas_bp.route('/lista')
@login_required
def lista():
    """
    Listagem de alertas disparados pelo sistema.
    RN05 e RNF06: Alertas são imutáveis (append-only) e não podem ser apagados.
    """
    page = request.args.get('page', 1, type=int)
    tipo_filtro = request.args.get('tipo', '').strip()
    data_inicio_str = request.args.get('data_inicio', '').strip()
    data_fim_str = request.args.get('data_fim', '').strip()

    query = Alerta.query

    if tipo_filtro in ('VALIDADE', 'ESTOQUE_MINIMO'):
        query = query.filter_by(tipo=tipo_filtro)

    if data_inicio_str:
        try:
            d_ini = datetime.strptime(data_inicio_str, '%Y-%m-%d').date()
            query = query.filter(Alerta.data_criacao >= datetime.combine(d_ini, time.min))
        except ValueError:
            pass

    if data_fim_str:
        try:
            d_fim = datetime.strptime(data_fim_str, '%Y-%m-%d').date()
            query = query.filter(Alerta.data_criacao <= datetime.combine(d_fim, time.max))
        except ValueError:
            pass

    pagination = query.order_by(Alerta.data_criacao.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template(
        'alertas/lista.html',
        alertas=pagination.items,
        pagination=pagination,
        tipo_filtro=tipo_filtro,
        data_inicio=data_inicio_str,
        data_fim=data_fim_str
    )


@alertas_bp.route('/verificar-agora', methods=['POST'])
@login_required
def verificar_agora():
    """Permite disparar a rotina de verificação manualmente a qualquer momento."""
    executar_verificacao_diaria()
    flash('Verificação de validade e estoque mínimo executada com sucesso!', 'info')
    return redirect(url_for('alertas.lista'))
