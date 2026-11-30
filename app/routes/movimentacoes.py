# -*- coding: utf-8 -*-
"""Rotas de movimentações de estoque (entrada e saída / venda)."""

from datetime import datetime, time
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.models.produto import Produto
from app.models.movimentacao import Movimentacao
from app.utils.decorators import admin_required
from app.utils.helpers import registrar_auditoria

movimentacoes_bp = Blueprint('movimentacoes', __name__, url_prefix='/movimentacoes')


@movimentacoes_bp.route('/registrar', methods=['GET', 'POST'])
@admin_required
def registrar():
    """
    Registra entrada ou saída de mercadoria.
    Operação exclusiva do DONO (RF04, UR04, RNF04).
    Permite informar quantidade em lote de uma única vez (UR02).
    """
    if request.method == 'POST':
        codigo_barras = request.form.get('codigo_barras', '').strip()
        tipo = request.form.get('tipo', '').strip().upper()
        quantidade_str = request.form.get('quantidade', '1').strip()

        if not codigo_barras:
            flash('Informe o código de barras do produto.', 'warning')
            return render_template('movimentacoes/registrar.html')

        try:
            quantidade = int(quantidade_str)
            if quantidade <= 0:
                raise ValueError()
        except ValueError:
            flash('A quantidade deve ser um número inteiro positivo maior que zero.', 'danger')
            return render_template('movimentacoes/registrar.html')

        if tipo not in ('ENTRADA', 'SAIDA'):
            flash('Tipo de movimentação inválido.', 'danger')
            return render_template('movimentacoes/registrar.html')

        produto = Produto.ativos().filter_by(codigo_barras=codigo_barras).first()
        if not produto:
            flash(f'Produto com código "{codigo_barras}" não encontrado no cadastro.', 'danger')
            return render_template('movimentacoes/registrar.html')

        # Se for SAÍDA (venda), verificar se há estoque suficiente
        if tipo == 'SAIDA':
            if produto.qtd_estoque < quantidade:
                flash(
                    f'Estoque insuficiente no depósito para o produto "{produto.nome}". '
                    f'Disponível: {produto.qtd_estoque}, Solicitado: {quantidade}.',
                    'danger'
                )
                return render_template('movimentacoes/registrar.html')
            produto.qtd_estoque -= quantidade
        else:
            # ENTRADA
            produto.qtd_estoque += quantidade

        # Criar registro de movimentação
        movimentacao = Movimentacao(
            produto_id=produto.id,
            usuario_id=current_user.id,
            tipo=tipo,
            quantidade=quantidade,
            data_hora=datetime.now()
        )
        db.session.add(movimentacao)
        db.session.commit()

        # Registrar em auditoria
        tipo_str = 'Entrada' if tipo == 'ENTRADA' else 'Saída (Venda)'
        registrar_auditoria(
            usuario_id=current_user.id,
            acao=f'MOVIMENTACAO_{tipo}',
            entidade='Movimentacao',
            entidade_id=movimentacao.id,
            detalhes=f'{tipo_str} de {quantidade} unidade(s) do produto {produto.nome} (cód: {produto.codigo_barras}). '
                     f'Novo saldo no depósito: {produto.qtd_estoque}.'
        )

        flash(
            f'{tipo_str} de {quantidade} unidade(s) registrada com sucesso para "{produto.nome}". '
            f'Saldo atual no depósito: {produto.qtd_estoque}.',
            'success'
        )
        return redirect(url_for('movimentacoes.registrar'))

    return render_template('movimentacoes/registrar.html')


@movimentacoes_bp.route('/historico')
@login_required
def historico():
    """Histórico paginado de todas as movimentações realizadas."""
    page = request.args.get('page', 1, type=int)
    data_inicio_str = request.args.get('data_inicio', '').strip()
    data_fim_str = request.args.get('data_fim', '').strip()

    query = Movimentacao.query

    if data_inicio_str:
        try:
            d_ini = datetime.strptime(data_inicio_str, '%Y-%m-%d').date()
            query = query.filter(Movimentacao.data_hora >= datetime.combine(d_ini, time.min))
        except ValueError:
            pass

    if data_fim_str:
        try:
            d_fim = datetime.strptime(data_fim_str, '%Y-%m-%d').date()
            query = query.filter(Movimentacao.data_hora <= datetime.combine(d_fim, time.max))
        except ValueError:
            pass

    pagination = query.order_by(Movimentacao.data_hora.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template(
        'movimentacoes/historico.html',
        movimentacoes=pagination.items,
        pagination=pagination,
        data_inicio=data_inicio_str,
        data_fim=data_fim_str
    )
