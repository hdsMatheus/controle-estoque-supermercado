# Modelo de Usuário do sistema de controle de estoque
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app import db


class Usuario(db.Model, UserMixin):
    """Modelo que representa um usuário do sistema."""
    __tablename__ = 'usuario'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nome = db.Column(db.String(100), nullable=False)
    login = db.Column(db.String(50), unique=True, nullable=False)
    senha_hash = db.Column(db.String(256), nullable=False)
    perfil = db.Column(db.String(20), nullable=False, default='FUNCIONARIO')  # DONO, GERENTE, FUNCIONARIO
    email = db.Column(db.String(120), nullable=False)
    ativo = db.Column(db.Boolean, default=True)
    criado_em = db.Column(db.DateTime, default=datetime.now)

    # Relacionamentos
    movimentacoes = db.relationship('Movimentacao', backref='usuario', lazy='dynamic')
    auditorias = db.relationship('Auditoria', backref='usuario', lazy='dynamic')
    consentimentos = db.relationship('Consentimento', backref='usuario', lazy='dynamic')

    def set_password(self, password):
        """Define a senha do usuário gerando um hash seguro."""
        self.senha_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verifica se a senha informada confere com o hash armazenado."""
        return check_password_hash(self.senha_hash, password)

    def is_dono(self):
        """Verifica se o usuário tem perfil de DONO."""
        return self.perfil == 'DONO'

    def is_gerente(self):
        """Verifica se o usuário tem perfil de GERENTE."""
        return self.perfil == 'GERENTE'

    def is_funcionario(self):
        """Verifica se o usuário tem perfil de FUNCIONARIO."""
        return self.perfil == 'FUNCIONARIO'

    def __repr__(self):
        return f'<Usuario {self.login} ({self.perfil})>'
