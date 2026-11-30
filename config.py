# Configurações do sistema de controle de estoque
import os

basedir = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Configuração base do aplicativo."""
    SECRET_KEY = os.environ.get('SECRET_KEY', 'chave-secreta-padrao-dev')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(basedir, 'app', 'static', 'uploads')
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2MB máximo para uploads

    # Configurações de e-mail
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'True').lower() in ('true', '1', 'yes')
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    # Na nuvem o e-mail sai pela API do Brevo (HTTPS), porque o Render bloqueia SMTP
    BREVO_API_KEY = os.environ.get('BREVO_API_KEY')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER')


class DevelopmentConfig(Config):
    """Configuração para ambiente de desenvolvimento."""
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL', 'sqlite:///' + os.path.join(basedir, 'estoque.db')
    )


class TestingConfig(Config):
    """Configuração para ambiente de testes."""
    TESTING = True
    EMAIL_EM_SEGUNDO_PLANO = False  # nos testes o e-mail é "enviado" na hora, para poder conferir
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(basedir, 'test.db')
    WTF_CSRF_ENABLED = False


def _url_do_banco():
    """DATABASE_URL da nuvem; alguns provedores mandam 'postgres://', que o SQLAlchemy não aceita."""
    url = os.environ.get('DATABASE_URL', 'sqlite:///' + os.path.join(basedir, 'estoque.db'))
    if url.startswith('postgres://'):
        url = 'postgresql://' + url[len('postgres://'):]
    return url


class ProductionConfig(Config):
    """Configuração para ambiente de produção (nuvem, atrás de HTTPS)."""
    SQLALCHEMY_DATABASE_URI = _url_do_banco()
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True}  # o banco gratuito derruba conexões paradas
    SESSION_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = 'https'
    ATRAS_DE_PROXY = True  # Render entrega a requisição por um proxy HTTPS
    REMEMBER_COOKIE_SECURE = True


# Dicionário de configurações disponíveis
config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
}
