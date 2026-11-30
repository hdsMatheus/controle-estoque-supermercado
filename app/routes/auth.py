# -*- coding: utf-8 -*-
"""Rotas de autenticação: login, logout, criação de conta e pedido de nova senha."""

from datetime import datetime

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from app import db
from app.models.usuario import Usuario
from app.models.pedido_senha import PedidoSenha
from app.utils.helpers import registrar_auditoria
from app.services.lgpd_service import registrar_consentimento
from app.services.senha_service import email_configurado, enviar_link_redefinicao, usuario_do_token

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Página de login do sistema."""
    # Se já está autenticado, redirecionar
    if current_user.is_authenticated:
        return redirect(url_for('produtos.lista'))

    # Se não existem usuários, redirecionar para registro
    if Usuario.query.count() == 0:
        return redirect(url_for('auth.registro'))

    if request.method == 'POST':
        login_input = request.form.get('login', '').strip()
        senha = request.form.get('senha', '')

        if not login_input or not senha:
            flash('Preencha todos os campos.', 'warning')
            return render_template('auth/login.html')

        usuario = Usuario.query.filter_by(login=login_input).first()

        if usuario and usuario.ativo and check_password_hash(usuario.senha_hash, senha):
            login_user(usuario)
            registrar_auditoria(
                usuario_id=usuario.id,
                acao='LOGIN',
                entidade='Usuario',
                entidade_id=usuario.id,
                detalhes=f'Usuário {usuario.login} realizou login.'
            )
            flash(f'Bem-vindo(a), {usuario.nome}!', 'success')
            # Redirecionar para a página solicitada ou para lista de produtos
            next_page = request.args.get('next')
            return redirect(next_page or url_for('produtos.lista'))
        else:
            flash('Login ou senha inválidos.', 'danger')

    return render_template('auth/login.html')


@auth_bp.route('/logout')
@login_required
def logout():
    """Encerra a sessão do usuário."""
    registrar_auditoria(
        usuario_id=current_user.id,
        acao='LOGOUT',
        entidade='Usuario',
        entidade_id=current_user.id,
        detalhes=f'Usuário {current_user.login} realizou logout.'
    )
    logout_user()
    flash('Você saiu do sistema.', 'info')
    return redirect(url_for('auth.login'))


def _validar_cadastro(form):
    """Valida os campos do formulário de conta. Devolve (dados, erros)."""
    dados = {
        'nome': form.get('nome', '').strip(),
        'login': form.get('login', '').strip(),
        'email': form.get('email', '').strip(),
    }
    senha = form.get('senha', '')

    erros = []
    if not dados['nome']:
        erros.append('O nome é obrigatório.')
    if not dados['login']:
        erros.append('O login é obrigatório.')
    elif Usuario.query.filter_by(login=dados['login']).first():
        erros.append(f'O login "{dados["login"]}" já está em uso.')
    if not dados['email']:
        erros.append('O e-mail é obrigatório.')
    if len(senha) < 6:
        erros.append('A senha deve ter pelo menos 6 caracteres.')
    if senha != form.get('confirmar_senha', ''):
        erros.append('As senhas não conferem.')
    if not form.get('consentimento'):
        erros.append('Você precisa aceitar os termos de uso e consentimento.')

    dados['senha_hash'] = generate_password_hash(senha)
    return dados, erros


def _criar_conta(dados, perfil, tipo_consentimento, detalhes_consentimento):
    usuario = Usuario(perfil=perfil, ativo=True, **dados)
    db.session.add(usuario)
    db.session.commit()

    registrar_consentimento(
        usuario_id=usuario.id,
        tipo=tipo_consentimento,
        detalhes=detalhes_consentimento
    )
    registrar_auditoria(
        usuario_id=usuario.id,
        acao='REGISTRO',
        entidade='Usuario',
        entidade_id=usuario.id,
        detalhes=f'Conta criada pelo próprio usuário: {usuario.login} ({perfil}).'
    )
    return usuario


@auth_bp.route('/registro', methods=['GET', 'POST'])
def registro():
    """
    Registro do primeiro usuário do sistema (DONO).
    Só é acessível quando não há nenhum usuário cadastrado.
    """
    if Usuario.query.count() > 0:
        flash('Registro fechado. Contate o administrador para criar sua conta.', 'warning')
        return redirect(url_for('auth.login'))

    if request.method == 'POST':
        dados, erros = _validar_cadastro(request.form)
        if erros:
            for erro in erros:
                flash(erro, 'danger')
            return render_template('auth/registro.html', primeiro=True)

        usuario = _criar_conta(
            dados, 'DONO', 'REGISTRO',
            'Consentimento dado no registro inicial do sistema. '
            'O usuário aceitou os termos de uso e política de privacidade.'
        )
        login_user(usuario)
        flash('Registro realizado com sucesso! Você é o proprietário do sistema.', 'success')
        return redirect(url_for('produtos.lista'))

    return render_template('auth/registro.html', primeiro=True)


@auth_bp.route('/criar-conta', methods=['GET', 'POST'])
def criar_conta():
    """
    Cadastro aberto na tela de login. A conta nasce como FUNCIONARIO
    (só consulta); quem promove para gerente é o dono, na tela de usuários.
    """
    if current_user.is_authenticated:
        return redirect(url_for('produtos.lista'))
    if Usuario.query.count() == 0:
        return redirect(url_for('auth.registro'))

    if request.method == 'POST':
        dados, erros = _validar_cadastro(request.form)
        if erros:
            for erro in erros:
                flash(erro, 'danger')
            return render_template('auth/registro.html', primeiro=False, form=request.form)

        _criar_conta(
            dados, 'FUNCIONARIO', 'AUTO_CADASTRO',
            'Consentimento dado pelo próprio usuário ao criar a conta na tela de login.'
        )
        flash('Conta criada. Entre com o usuário e a senha que você escolheu.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/registro.html', primeiro=False, form={})


@auth_bp.route('/esqueci-senha', methods=['GET', 'POST'])
def esqueci_senha():
    """
    Com e-mail configurado, manda para o e-mail cadastrado um link de uso único
    que vale 1 hora. Sem e-mail (ou se o envio falhar), deixa um pedido em
    aberto para o dono, que define a senha nova em Administração > Usuários.
    A resposta é a mesma exista o usuário ou não, para a tela não servir para
    descobrir logins.
    """
    if current_user.is_authenticated:
        return redirect(url_for('produtos.lista'))

    com_email = email_configurado()

    if request.method == 'POST':
        login_input = request.form.get('login', '').strip()
        if not login_input:
            flash('Informe o seu usuário ou e-mail.', 'warning')
            return render_template('auth/esqueci_senha.html', com_email=com_email)

        usuario = (Usuario.query.filter_by(login=login_input, ativo=True).first()
                   or Usuario.query.filter(db.func.lower(Usuario.email) == login_input.lower(),
                                           Usuario.ativo.is_(True)).first())

        if usuario and enviar_link_redefinicao(usuario):
            registrar_auditoria(
                usuario_id=usuario.id,
                acao='LINK_SENHA_ENVIADO',
                entidade='Usuario',
                entidade_id=usuario.id,
                detalhes=f'Link de redefinição de senha enviado ao e-mail de {usuario.login}.'
            )
        elif usuario and not PedidoSenha.abertos().filter_by(usuario_id=usuario.id).first():
            db.session.add(PedidoSenha(usuario_id=usuario.id))
            db.session.commit()
            registrar_auditoria(
                usuario_id=usuario.id,
                acao='PEDIDO_SENHA',
                entidade='Usuario',
                entidade_id=usuario.id,
                detalhes=f'Pedido de nova senha para o usuário {usuario.login}.'
            )

        if com_email:
            flash('Se existir uma conta com esses dados, enviamos um link para o e-mail cadastrado. '
                  'Ele vale por 1 hora. Se não chegar, procure o dono da loja.', 'info')
        else:
            flash('Pedido enviado. Procure o dono da loja para receber a senha nova.', 'info')
        return redirect(url_for('auth.login'))

    return render_template('auth/esqueci_senha.html', com_email=com_email)


@auth_bp.route('/redefinir/<token>', methods=['GET', 'POST'])
def redefinir_senha(token):
    """Página aberta pelo link do e-mail: a pessoa escolhe a senha nova."""
    if current_user.is_authenticated:
        logout_user()

    usuario = usuario_do_token(token)
    if not usuario:
        flash('Este link é inválido, já foi usado ou passou de 1 hora. Peça um novo.', 'warning')
        return redirect(url_for('auth.esqueci_senha'))

    if request.method == 'POST':
        senha = request.form.get('senha', '')
        confirmar = request.form.get('confirmar_senha', '')
        if len(senha) < 6:
            flash('A senha deve ter pelo menos 6 caracteres.', 'danger')
        elif senha != confirmar:
            flash('As senhas não conferem.', 'danger')
        else:
            usuario.set_password(senha)
            for pedido in PedidoSenha.abertos().filter_by(usuario_id=usuario.id):
                pedido.atendido_em = datetime.now()
            db.session.commit()
            registrar_auditoria(
                usuario_id=usuario.id,
                acao='SENHA_REDEFINIDA_EMAIL',
                entidade='Usuario',
                entidade_id=usuario.id,
                detalhes=f'{usuario.login} trocou a senha pelo link enviado ao e-mail.'
            )
            flash('Senha trocada. Entre com a senha nova.', 'success')
            return redirect(url_for('auth.login'))

    return render_template('auth/redefinir_por_email.html', usuario=usuario)
