# -*- coding: utf-8 -*-
"""Rotas administrativas: gestão de usuários, auditoria e conformidade LGPD."""

from datetime import datetime, time
from flask import Blueprint, render_template, redirect, url_for, flash, request
from werkzeug.security import generate_password_hash
from app import db
from app.models.usuario import Usuario
from app.models.auditoria import Auditoria
from app.models.pedido_senha import PedidoSenha
from app.utils.decorators import admin_required
from app.utils.helpers import registrar_auditoria
from app.services.lgpd_service import registrar_consentimento, excluir_dados_pessoais

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


@admin_bp.route('/usuarios')
@admin_required
def usuarios():
    """Listagem de todos os usuários do sistema para o administrador."""
    todos_usuarios = Usuario.query.order_by(Usuario.criado_em.asc()).all()
    pediram_senha = {p.usuario_id for p in PedidoSenha.abertos().all()}
    return render_template(
        'admin/usuarios.html',
        usuarios=todos_usuarios,
        pediram_senha=pediram_senha
    )


@admin_bp.route('/criar-usuario', methods=['GET', 'POST'])
@admin_required
def criar_usuario():
    """
    Criação de novos usuários pelo DONO.
    Pode criar usuários com perfil GERENTE ou FUNCIONARIO (RN01, RF03).
    """
    from flask_login import current_user

    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        login_input = request.form.get('login', '').strip()
        email = request.form.get('email', '').strip()
        senha = request.form.get('senha', '')
        confirmar_senha = request.form.get('confirmar_senha', '')
        perfil = request.form.get('perfil', 'FUNCIONARIO').strip().upper()
        consentimento = request.form.get('consentimento')

        erros = []
        if not nome:
            erros.append('O nome do usuário é obrigatório.')
        if not login_input:
            erros.append('O login é obrigatório.')
        if not email:
            erros.append('O e-mail é obrigatório.')
        if not senha:
            erros.append('A senha é obrigatória.')
        if len(senha) < 6:
            erros.append('A senha deve ter no mínimo 6 caracteres.')
        if senha != confirmar_senha:
            erros.append('As senhas não conferem.')
        if perfil not in ('GERENTE', 'FUNCIONARIO'):
            erros.append('Perfil inválido. Só é possível criar Gerente ou Funcionário.')
        if not consentimento:
            erros.append('É obrigatório registrar o consentimento para uso de dados (LGPD - RF09).')

        if Usuario.query.filter_by(login=login_input).first():
            erros.append(f'O login "{login_input}" já está em uso por outro usuário.')

        if erros:
            for erro in erros:
                flash(erro, 'danger')
            return render_template('admin/criar_usuario.html')

        novo_usuario = Usuario(
            nome=nome,
            login=login_input,
            senha_hash=generate_password_hash(senha),
            perfil=perfil,
            email=email,
            ativo=True
        )
        db.session.add(novo_usuario)
        db.session.commit()

        # Registro de consentimento LGPD (RF09)
        registrar_consentimento(
            usuario_id=novo_usuario.id,
            tipo='CADASTRO_PELO_ADMIN',
            detalhes=f'Consentimento registrado pelo administrador para o usuário {nome} (perfil: {perfil}).'
        )

        # Auditoria da criação
        registrar_auditoria(
            usuario_id=current_user.id,
            acao='CRIACAO_USUARIO',
            entidade='Usuario',
            entidade_id=novo_usuario.id,
            detalhes=f'Usuário {login_input} criado com perfil {perfil}.'
        )

        flash(f'Usuário "{nome}" ({perfil}) cadastrado com sucesso!', 'success')
        return redirect(url_for('admin.usuarios'))

    return render_template('admin/criar_usuario.html')


@admin_bp.route('/auditoria')
@admin_required
def auditoria():
    """
    Consulta paginada do log de auditoria do sistema.
    RN05 e RNF06: Registros de auditoria são imutáveis e não podem ser apagados.
    """
    page = request.args.get('page', 1, type=int)
    data_inicio_str = request.args.get('data_inicio', '').strip()
    data_fim_str = request.args.get('data_fim', '').strip()

    query = Auditoria.query

    if data_inicio_str:
        try:
            d_ini = datetime.strptime(data_inicio_str, '%Y-%m-%d').date()
            query = query.filter(Auditoria.data_hora >= datetime.combine(d_ini, time.min))
        except ValueError:
            pass

    if data_fim_str:
        try:
            d_fim = datetime.strptime(data_fim_str, '%Y-%m-%d').date()
            query = query.filter(Auditoria.data_hora <= datetime.combine(d_fim, time.max))
        except ValueError:
            pass

    pagination = query.order_by(Auditoria.data_hora.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template(
        'admin/auditoria.html',
        registros=pagination.items,
        pagination=pagination,
        data_inicio=data_inicio_str,
        data_fim=data_fim_str
    )


@admin_bp.route('/excluir-dados/<int:id>', methods=['POST'])
@admin_required
def excluir_dados(id):
    """
    Atende ao direito de exclusão da LGPD (RF09 / RNF09).
    Remove dados pessoais e substitui identificação por código anônimo na auditoria.
    """
    from flask_login import current_user

    usuario = Usuario.query.get_or_404(id)

    # Impedir exclusão do próprio administrador ativo que está logado
    if usuario.id == current_user.id:
        flash('Não é possível excluir os dados da sua própria conta de administrador em sessão ativa.', 'danger')
        return redirect(url_for('admin.usuarios'))

    login_antigo = usuario.login
    excluir_dados_pessoais(id)

    for pedido in PedidoSenha.abertos().filter_by(usuario_id=id):
        pedido.atendido_em = datetime.now()
    db.session.commit()

    registrar_auditoria(
        usuario_id=current_user.id,
        acao='EXCLUSAO_LGPD',
        entidade='Usuario',
        entidade_id=id,
        detalhes=f'Dados pessoais do usuário (login anterior: {login_antigo}) excluídos e anonimizados conforme a LGPD.'
    )

    flash('Dados pessoais excluídos com sucesso. Registros de auditoria foram devidamente anonimizados.', 'success')
    return redirect(url_for('admin.usuarios'))


@admin_bp.route('/redefinir-senha/<int:id>', methods=['GET', 'POST'])
@admin_required
def redefinir_senha(id):
    """O dono define uma senha nova para o usuário e fecha os pedidos em aberto."""
    from flask_login import current_user

    usuario = Usuario.query.get_or_404(id)
    if not usuario.ativo:
        flash('Este usuário teve os dados excluídos e não pode mais entrar.', 'warning')
        return redirect(url_for('admin.usuarios'))

    if request.method == 'POST':
        senha = request.form.get('senha', '')
        if len(senha) < 6:
            flash('A senha deve ter pelo menos 6 caracteres.', 'danger')
        elif senha != request.form.get('confirmar_senha', ''):
            flash('As senhas não conferem.', 'danger')
        else:
            usuario.set_password(senha)
            for pedido in PedidoSenha.abertos().filter_by(usuario_id=usuario.id):
                pedido.atendido_em = datetime.now()
            db.session.commit()

            registrar_auditoria(
                usuario_id=current_user.id,
                acao='REDEFINICAO_SENHA',
                entidade='Usuario',
                entidade_id=usuario.id,
                detalhes=f'Senha do usuário {usuario.login} redefinida pelo administrador.'
            )
            flash(f'Senha de {usuario.nome} redefinida. Passe a senha nova para ele(a).', 'success')
            return redirect(url_for('admin.usuarios'))

    return render_template('admin/redefinir_senha.html', usuario=usuario)


@admin_bp.route('/alterar-perfil/<int:id>', methods=['POST'])
@admin_required
def alterar_perfil(id):
    """Troca o perfil entre funcionário e gerente. O perfil de dono não muda por aqui."""
    from flask_login import current_user

    usuario = Usuario.query.get_or_404(id)
    perfil = request.form.get('perfil', '').strip().upper()

    if usuario.perfil == 'DONO' or not usuario.ativo or perfil not in ('GERENTE', 'FUNCIONARIO'):
        flash('Não é possível alterar o perfil deste usuário.', 'danger')
        return redirect(url_for('admin.usuarios'))

    antigo = usuario.perfil
    usuario.perfil = perfil
    db.session.commit()

    registrar_auditoria(
        usuario_id=current_user.id,
        acao='ALTERACAO_PERFIL',
        entidade='Usuario',
        entidade_id=usuario.id,
        detalhes=f'Perfil do usuário {usuario.login} alterado de {antigo} para {perfil}.'
    )
    flash(f'{usuario.nome} agora é {"gerente" if perfil == "GERENTE" else "funcionário"}.', 'success')
    return redirect(url_for('admin.usuarios'))
