# Fábrica de aplicação Flask para o sistema de controle de estoque
import os
import click
from flask import Flask, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_mail import Mail
from apscheduler.schedulers.background import BackgroundScheduler

from config import config

# Extensões Flask inicializadas sem app (padrão factory)
db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Faça login para acessar o sistema.'
mail = Mail()
scheduler = BackgroundScheduler()


def create_app(config_name='development'):
    """Cria e configura a instância do aplicativo Flask."""
    app = Flask(__name__)
    app.config.from_object(config[config_name])

    # Na nuvem, o link do e-mail de senha precisa sair com https:// e o endereço público
    if app.config.get('ATRAS_DE_PROXY'):
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    # Carregar variáveis de ambiente do arquivo .env
    from dotenv import load_dotenv
    load_dotenv()

    # Inicializar extensões com o app
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    mail.init_app(app)

    # Configurar o carregador de usuário para o Flask-Login
    @login_manager.user_loader
    def load_user(user_id):
        from app.models.usuario import Usuario
        return Usuario.query.get(int(user_id))

    # Criar pasta de uploads se não existir
    upload_folder = app.config.get('UPLOAD_FOLDER')
    if upload_folder and not os.path.exists(upload_folder):
        os.makedirs(upload_folder, exist_ok=True)

    # Registrar blueprints
    from app.routes.auth import auth_bp
    from app.routes.produtos import produtos_bp
    from app.routes.movimentacoes import movimentacoes_bp
    from app.routes.fornecedores import fornecedores_bp
    from app.routes.alertas import alertas_bp
    from app.routes.relatorios import relatorios_bp
    from app.routes.admin import admin_bp

    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(produtos_bp, url_prefix='/produtos')
    app.register_blueprint(movimentacoes_bp, url_prefix='/movimentacoes')
    app.register_blueprint(fornecedores_bp, url_prefix='/fornecedores')
    app.register_blueprint(alertas_bp, url_prefix='/alertas')
    app.register_blueprint(relatorios_bp, url_prefix='/relatorios')
    app.register_blueprint(admin_bp, url_prefix='/admin')

    # Rota raiz redireciona para lista de produtos
    @app.route('/')
    def index():
        return redirect(url_for('produtos.lista'))

    # 1234.5 -> "1.234,50"
    @app.template_filter('dinheiro')
    def dinheiro(valor):
        texto = f'{(valor or 0):,.2f}'
        return texto.replace(',', '_').replace('.', ',').replace('_', '.')

    # Quantos pedidos de senha esperam o dono (aparece no menu)
    @app.context_processor
    def pedidos_de_senha():
        from flask_login import current_user
        from app.models.pedido_senha import PedidoSenha
        if current_user.is_authenticated and current_user.is_dono():
            return {'pedidos_senha_abertos': PedidoSenha.abertos().count()}
        return {'pedidos_senha_abertos': 0}

    # flask --app run redefinir-senha <login>
    # Saída para o dono que esqueceu a própria senha: só quem tem acesso ao servidor consegue usar.
    @app.cli.command('redefinir-senha')
    @click.argument('login')
    def redefinir_senha_cli(login):
        from app.models.usuario import Usuario
        usuario = Usuario.query.filter_by(login=login, ativo=True).first()
        if not usuario:
            raise click.ClickException(f'Usuário "{login}" não encontrado.')
        senha = click.prompt('Senha nova', hide_input=True, confirmation_prompt='Repita a senha')
        if len(senha) < 6:
            raise click.ClickException('A senha deve ter pelo menos 6 caracteres.')
        usuario.set_password(senha)
        db.session.commit()
        click.echo(f'Senha de {usuario.login} redefinida.')

    # Iniciar o agendador de tarefas (verificação diária de alertas)
    if not app.config.get('TESTING', False):
        _iniciar_agendador(app)

    # Importar modelos para garantir que estejam registrados no SQLAlchemy
    from app import models  # noqa: F401

    # Garantir a criação automática de todas as tabelas no banco de dados
    with app.app_context():
        db.create_all()
        _garantir_coluna_ativo()

    return app


def _garantir_coluna_ativo():
    """Bancos criados antes da exclusão de produtos não têm a coluna produto.ativo."""
    from sqlalchemy import inspect, text
    colunas = {c['name'] for c in inspect(db.engine).get_columns('produto')}
    if 'ativo' not in colunas:
        with db.engine.begin() as con:
            con.execute(text('ALTER TABLE produto ADD COLUMN ativo BOOLEAN NOT NULL DEFAULT 1'))


def _iniciar_agendador(app):
    """Inicia o agendador APScheduler para verificações periódicas."""
    from app.utils.alertas_service import verificar_alertas

    def job_verificar_alertas():
        """Job que executa a verificação de alertas dentro do contexto do app."""
        with app.app_context():
            verificar_alertas()

    # Agendar verificação diária às 06:00
    if not scheduler.running:
        scheduler.add_job(
            func=job_verificar_alertas,
            trigger='cron',
            hour=6,
            minute=0,
            id='verificar_alertas_diario',
            replace_existing=True
        )
        scheduler.start()
