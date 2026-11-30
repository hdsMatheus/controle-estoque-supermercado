# -*- coding: utf-8 -*-
"""Rotas do módulo de fornecedores (cadastro, consulta, edição e exclusão)."""

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.models.fornecedor import Fornecedor
from app.models.produto import Produto
from app.utils.decorators import escrita_required, admin_required
from app.utils.helpers import registrar_auditoria

fornecedores_bp = Blueprint('fornecedores', __name__, url_prefix='/fornecedores')


@fornecedores_bp.route('/lista')
@login_required
def lista():
    """Listagem de todos os fornecedores cadastrados."""
    fornecedores = Fornecedor.query.order_by(Fornecedor.nome.asc()).all()
    return render_template('fornecedores/lista.html', fornecedores=fornecedores)


@fornecedores_bp.route('/cadastro', methods=['GET', 'POST'])
@escrita_required
def cadastro():
    """Cadastro de fornecedor (DONO e GERENTE)."""
    todos_produtos = Produto.ativos().order_by(Produto.nome.asc()).all()

    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        contato = request.form.get('contato', '').strip()
        produto_ids = request.form.getlist('produtos')

        if not nome or not contato:
            flash('Nome e contato do fornecedor são obrigatórios.', 'warning')
            return render_template('fornecedores/cadastro.html', produtos=todos_produtos)

        fornecedor = Fornecedor(nome=nome, contato=contato)

        if produto_ids:
            for p_id in produto_ids:
                p = Produto.query.get(int(p_id))
                if p:
                    fornecedor.produtos.append(p)

        db.session.add(fornecedor)
        db.session.commit()

        registrar_auditoria(
            usuario_id=current_user.id,
            acao='CADASTRO_FORNECEDOR',
            entidade='Fornecedor',
            entidade_id=fornecedor.id,
            detalhes=f'Fornecedor {fornecedor.nome} cadastrado com sucesso.'
        )

        flash(f'Fornecedor "{fornecedor.nome}" cadastrado com sucesso!', 'success')
        return redirect(url_for('fornecedores.lista'))

    return render_template('fornecedores/cadastro.html', produtos=todos_produtos)


@fornecedores_bp.route('/editar/<int:id>', methods=['GET', 'POST'])
@escrita_required
def editar(id):
    """Edição de dados do fornecedor."""
    fornecedor = Fornecedor.query.get_or_404(id)
    todos_produtos = Produto.ativos().order_by(Produto.nome.asc()).all()

    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        contato = request.form.get('contato', '').strip()
        produto_ids = request.form.getlist('produtos')

        if not nome or not contato:
            flash('Nome e contato são obrigatórios.', 'warning')
            return render_template(
                'fornecedores/editar.html',
                fornecedor=fornecedor,
                produtos=todos_produtos
            )

        fornecedor.nome = nome
        fornecedor.contato = contato

        # Atualizar produtos vinculados
        fornecedor.produtos = []
        if produto_ids:
            for p_id in produto_ids:
                p = Produto.query.get(int(p_id))
                if p:
                    fornecedor.produtos.append(p)

        db.session.commit()

        registrar_auditoria(
            usuario_id=current_user.id,
            acao='EDICAO_FORNECEDOR',
            entidade='Fornecedor',
            entidade_id=fornecedor.id,
            detalhes=f'Fornecedor {fornecedor.nome} atualizado.'
        )

        flash(f'Fornecedor "{fornecedor.nome}" atualizado com sucesso!', 'success')
        return redirect(url_for('fornecedores.lista'))

    return render_template(
        'fornecedores/editar.html',
        fornecedor=fornecedor,
        produtos=todos_produtos
    )


@fornecedores_bp.route('/excluir/<int:id>', methods=['POST'])
@admin_required
def excluir(id):
    """Exclusão de fornecedor (apenas DONO)."""
    fornecedor = Fornecedor.query.get_or_404(id)
    nome = fornecedor.nome

    db.session.delete(fornecedor)
    db.session.commit()

    registrar_auditoria(
        usuario_id=current_user.id,
        acao='EXCLUSAO_FORNECEDOR',
        entidade='Fornecedor',
        entidade_id=id,
        detalhes=f'Fornecedor {nome} (ID {id}) foi excluído do sistema.'
    )

    flash(f'Fornecedor "{nome}" excluído com sucesso.', 'info')
    return redirect(url_for('fornecedores.lista'))
