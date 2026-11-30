# Decoradores de autorização do sistema de controle de estoque
import functools
from flask import abort
from flask_login import current_user, login_required


def admin_required(f):
    """Decorador que restringe o acesso apenas ao DONO do sistema."""
    @functools.wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.perfil != 'DONO':
            abort(403)
        return f(*args, **kwargs)
    return decorated_function


def gerente_required(f):
    """Decorador que restringe o acesso ao DONO e GERENTE."""
    @functools.wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.perfil not in ('DONO', 'GERENTE'):
            abort(403)
        return f(*args, **kwargs)
    return decorated_function


def escrita_required(f):
    """Decorador que restringe operações de escrita em produtos ao DONO e GERENTE."""
    @functools.wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.perfil not in ('DONO', 'GERENTE'):
            abort(403)
        return f(*args, **kwargs)
    return decorated_function
