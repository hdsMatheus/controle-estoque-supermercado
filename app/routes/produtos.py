# -*- coding: utf-8 -*-
"""Rotas do módulo de produtos: listagem, busca por código, cadastro e edição."""

import os
import uuid
from datetime import datetime
from flask import (
    Blueprint, render_template, redirect, url_for,
    flash, request, abort, current_app
)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app import db
from app.models.produto import Produto
from app.models.fornecedor import Fornecedor
from app.utils.decorators import escrita_required, admin_required
from app.utils.helpers import registrar_auditoria, allowed_file

produtos_bp = Blueprint('produtos', __name__, url_prefix='/produtos')


@produtos_bp.route('/lista')
@login_required
def lista():
    """Listagem paginada de produtos."""
    page = request.args.get('page', 1, type=int)
    termo_busca = request.args.get('q', '').strip()

    query = Produto.ativos()
    if termo_busca:
        query = query.filter(
            (Produto.nome.ilike(f'%{termo_busca}%')) |
            (Produto.codigo_barras.ilike(f'%{termo_busca}%'))
        )

    pagination = query.order_by(Produto.nome.asc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template(
        'produtos/lista.html',
        produtos=pagination.items,
        pagination=pagination,
        termo_busca=termo_busca
    )


@produtos_bp.route('/buscar', methods=['POST'])
@login_required
def buscar():
    """
    Recebe o código de barras digitado.
    Se o produto existir, redireciona para a página de detalhes.
    Se não existir, redireciona para a tela de cadastro com o código preenchido.
    """
    codigo = request.form.get('codigo_barras', '').strip()
    if not codigo:
        flash('Por favor, informe um código de barras.', 'warning')
        return redirect(url_for('produtos.lista'))

    produto = Produto.ativos().filter_by(codigo_barras=codigo).first()
    if produto:
        return redirect(url_for('produtos.detalhe', id=produto.id))

    flash(f'Produto com código {codigo} não encontrado. Preencha os dados para cadastrá-lo.', 'info')
    return redirect(url_for('produtos.cadastro', codigo_barras=codigo))


@produtos_bp.route('/cadastro', methods=['GET', 'POST'])
@escrita_required
def cadastro():
    """Cadastro de novo produto (acessível para DONO e GERENTE)."""
    codigo_preenchido = request.args.get('codigo_barras', '').strip()
    todos_fornecedores = Fornecedor.query.order_by(Fornecedor.nome.asc()).all()

    if request.method == 'POST':
        codigo_barras = request.form.get('codigo_barras', '').strip()
        nome = request.form.get('nome', '').strip()
        qtd_estoque = int(request.form.get('qtd_estoque', 0) or 0)
        qtd_prateleira = int(request.form.get('qtd_prateleira', 0) or 0)
        data_validade_str = request.form.get('validade', '').strip()
        fornecedor_ids = request.form.getlist('fornecedores')

        # Validação básica
        erros = []
        if not codigo_barras:
            erros.append('Código de barras é obrigatório.')
        if not nome:
            erros.append('Nome do produto é obrigatório.')
        if not data_validade_str:
            erros.append('Data de validade é obrigatória.')

        # Um produto excluído que tinha histórico continua no banco com o mesmo código;
        # cadastrar o código de novo reativa esse registro em vez de criar outro.
        existente = Produto.query.filter_by(codigo_barras=codigo_barras).first()
        if existente and existente.ativo:
            erros.append(f'Já existe um produto com o código de barras {codigo_barras}.')

        try:
            validade = datetime.strptime(data_validade_str, '%Y-%m-%d').date()
        except (ValueError, TypeError):
            erros.append('Formato de data de validade inválido. Use AAAA-MM-DD.')
            validade = None

        # Preços e configurações de estoque mínimo (regras de permissão)
        preco_custo = float(request.form.get('preco_custo', 0.0) or 0.0)
        preco_venda = float(request.form.get('preco_venda', 0.0) or 0.0)
        qtd_minima = int(request.form.get('qtd_minima', 0) or 0)
        dias_antecedencia = int(request.form.get('dias_antecedencia', 7) or 7)

        if dias_antecedencia < 1:
            erros.append('A antecedência mínima para alerta de validade deve ser de pelo menos 1 dia.')

        if erros:
            for erro in erros:
                flash(erro, 'danger')
            return render_template(
                'produtos/cadastro.html',
                codigo_barras=codigo_barras,
                fornecedores=todos_fornecedores
            )

        # Upload de foto opcional
        foto_path = None
        if 'foto' in request.files:
            file = request.files['foto']
            if file and file.filename and allowed_file(file.filename):
                ext = secure_filename(file.filename).rsplit('.', 1)[1].lower()
                novo_nome = f'{uuid.uuid4().hex}.{ext}'
                caminho_salvar = os.path.join(current_app.config['UPLOAD_FOLDER'], novo_nome)
                file.save(caminho_salvar)
                foto_path = f'uploads/{novo_nome}'

        dados = dict(
            codigo_barras=codigo_barras,
            nome=nome,
            qtd_estoque=qtd_estoque,
            qtd_prateleira=qtd_prateleira,
            preco_custo=preco_custo,
            preco_venda=preco_venda,
            validade=validade,
            qtd_minima=qtd_minima,
            dias_antecedencia=dias_antecedencia
        )
        reativado = existente is not None
        if reativado:
            produto = existente
            for campo, valor in dados.items():
                setattr(produto, campo, valor)
            produto.ativo = True
            if foto_path:
                produto.foto_path = foto_path
            for f_antigo in produto.fornecedores.all():
                produto.fornecedores.remove(f_antigo)
        else:
            produto = Produto(foto_path=foto_path, **dados)

        # Associar fornecedores selecionados
        if fornecedor_ids:
            for f_id in fornecedor_ids:
                f_obj = Fornecedor.query.get(int(f_id))
                if f_obj:
                    produto.fornecedores.append(f_obj)

        db.session.add(produto)
        db.session.commit()

        registrar_auditoria(
            usuario_id=current_user.id,
            acao='REATIVACAO_PRODUTO' if reativado else 'CADASTRO_PRODUTO',
            entidade='Produto',
            entidade_id=produto.id,
            detalhes=f'Produto {produto.nome} (cód: {produto.codigo_barras}) '
                     + ('reativado com dados novos.' if reativado else 'cadastrado com sucesso.')
        )

        if reativado:
            flash(f'Produto "{produto.nome}" cadastrado de novo. O histórico antigo dele foi mantido.', 'success')
        else:
            flash(f'Produto "{produto.nome}" cadastrado com sucesso!', 'success')
        return redirect(url_for('produtos.detalhe', id=produto.id))

    return render_template(
        'produtos/cadastro.html',
        codigo_barras=codigo_preenchido,
        fornecedores=todos_fornecedores
    )


@produtos_bp.route('/detalhe/<int:id>')
@login_required
def detalhe(id):
    """Exibe os dados detalhados do produto."""
    produto = Produto.query.get_or_404(id)
    if not produto.ativo:
        abort(404)
    return render_template('produtos/detalhe.html', produto=produto)


@produtos_bp.route('/excluir/<int:id>', methods=['POST'])
@admin_required
def excluir(id):
    """
    Exclusão de produto (apenas DONO).
    Sem movimentações nem alertas, o produto é apagado do banco. Com histórico, ele
    só deixa de aparecer: alertas não podem ser apagados (RN05) e as movimentações
    são a prova do que entrou e saiu.
    """
    produto = Produto.query.get_or_404(id)
    if not produto.ativo:
        abort(404)

    nome, codigo = produto.nome, produto.codigo_barras
    tem_historico = produto.movimentacoes.count() > 0 or produto.alertas.count() > 0

    if tem_historico:
        produto.ativo = False
        detalhes = f'Produto {nome} (cód: {codigo}) excluído; histórico mantido.'
    else:
        for f in produto.fornecedores.all():
            produto.fornecedores.remove(f)
        db.session.delete(produto)
        detalhes = f'Produto {nome} (cód: {codigo}) apagado do banco (não tinha histórico).'
    db.session.commit()

    registrar_auditoria(
        usuario_id=current_user.id,
        acao='EXCLUSAO_PRODUTO',
        entidade='Produto',
        entidade_id=id,
        detalhes=detalhes
    )
    flash(f'Produto "{nome}" excluído.', 'info')
    return redirect(url_for('produtos.lista'))


@produtos_bp.route('/editar/<int:id>', methods=['GET', 'POST'])
@escrita_required
def editar(id):
    """
    Edição de produto.
    DONO pode alterar todos os campos.
    GERENTE pode editar nome, quantidades e validade, mas NÃO altera preços nem qtd_minima (RN02 e RN04).
    """
    produto = Produto.query.get_or_404(id)
    if not produto.ativo:
        abort(404)
    todos_fornecedores = Fornecedor.query.order_by(Fornecedor.nome.asc()).all()

    if request.method == 'POST':
        codigo_barras = request.form.get('codigo_barras', '').strip()
        nome = request.form.get('nome', '').strip()
        qtd_estoque = int(request.form.get('qtd_estoque', produto.qtd_estoque) or 0)
        qtd_prateleira = int(request.form.get('qtd_prateleira', produto.qtd_prateleira) or 0)
        data_validade_str = request.form.get('validade', '').strip()
        fornecedor_ids = request.form.getlist('fornecedores')

        erros = []
        if not codigo_barras:
            erros.append('Código de barras é obrigatório.')
        if not nome:
            erros.append('Nome é obrigatório.')

        # Verificar unicidade do código de barras se alterado
        if codigo_barras != produto.codigo_barras:
            outro = Produto.query.filter_by(codigo_barras=codigo_barras).first()
            if outro:
                erros.append(f'Já existe outro produto com o código de barras {codigo_barras}.')

        if data_validade_str:
            try:
                produto.validade = datetime.strptime(data_validade_str, '%Y-%m-%d').date()
            except (ValueError, TypeError):
                erros.append('Formato de data de validade inválido.')

        # Regras de Negócio RN02 e RN04: Apenas DONO edita preços e quantidade mínima
        if current_user.is_dono():
            try:
                produto.preco_custo = float(request.form.get('preco_custo', produto.preco_custo) or 0.0)
                produto.preco_venda = float(request.form.get('preco_venda', produto.preco_venda) or 0.0)
                produto.qtd_minima = int(request.form.get('qtd_minima', produto.qtd_minima) or 0)
                dias_ant = int(request.form.get('dias_antecedencia', produto.dias_antecedencia) or 7)
                if dias_ant < 1:
                    erros.append('A antecedência mínima não pode ser menor que 1 dia (RN03).')
                else:
                    produto.dias_antecedencia = dias_ant
            except (ValueError, TypeError):
                erros.append('Valores numéricos inválidos para preços ou configurações.')

        if erros:
            for erro in erros:
                flash(erro, 'danger')
            return render_template(
                'produtos/editar.html',
                produto=produto,
                fornecedores=todos_fornecedores
            )

        # Upload de nova foto (opcional)
        if 'foto' in request.files:
            file = request.files['foto']
            if file and file.filename and allowed_file(file.filename):
                ext = secure_filename(file.filename).rsplit('.', 1)[1].lower()
                novo_nome = f'{uuid.uuid4().hex}.{ext}'
                caminho_salvar = os.path.join(current_app.config['UPLOAD_FOLDER'], novo_nome)
                file.save(caminho_salvar)
                produto.foto_path = f'uploads/{novo_nome}'

        produto.codigo_barras = codigo_barras
        produto.nome = nome
        produto.qtd_estoque = qtd_estoque
        produto.qtd_prateleira = qtd_prateleira

        # Atualizar fornecedores
        produto.fornecedores = []
        if fornecedor_ids:
            for f_id in fornecedor_ids:
                f_obj = Fornecedor.query.get(int(f_id))
                if f_obj:
                    produto.fornecedores.append(f_obj)

        db.session.commit()

        registrar_auditoria(
            usuario_id=current_user.id,
            acao='EDICAO_PRODUTO',
            entidade='Produto',
            entidade_id=produto.id,
            detalhes=f'Produto {produto.nome} (cód: {produto.codigo_barras}) atualizado.'
        )

        flash('Produto atualizado com sucesso!', 'success')
        return redirect(url_for('produtos.detalhe', id=produto.id))

    return render_template(
        'produtos/editar.html',
        produto=produto,
        fornecedores=todos_fornecedores
    )
