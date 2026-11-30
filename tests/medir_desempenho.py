# -*- coding: utf-8 -*-
"""
CT11 (RNF01 e RNF02): desempenho da leitura do código de barras com 20.000 produtos.

Cria um banco temporário (não mexe no estoque.db), cadastra 20.000 produtos, faz 30 leituras
de código como a tela faz (POST /produtos/buscar até abrir a ficha) e abre a página 500 da
listagem. Cada leitura tem que responder em até 2 segundos.

Executar com:  python tests/medir_desempenho.py
Não começa com test_, então o pytest não roda junto (leva alguns segundos para popular).
"""
import os
import random
import statistics
import sys
import tempfile
import time
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

import config as cfg  # noqa: E402

PASTA = tempfile.mkdtemp(prefix='estoque_ct11_')
N_PRODUTOS = 20000
N_LEITURAS = 30
LIMITE_MS = 2000


class DesempenhoConfig(cfg.Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(PASTA, 'ct11.db')


cfg.config['desempenho'] = DesempenhoConfig

from werkzeug.security import generate_password_hash  # noqa: E402
from app import create_app, db  # noqa: E402
from app.models.usuario import Usuario  # noqa: E402
from app.models.produto import Produto  # noqa: E402


def main():
    app = create_app('desempenho')
    with app.app_context():
        db.session.add(Usuario(nome='Dono', login='dono', senha_hash=generate_password_hash('senha123'),
                               perfil='DONO', email='dono@exemplo.com', ativo=True))
        hoje = date.today()
        db.session.bulk_insert_mappings(Produto, [
            dict(codigo_barras=f'789{i:010d}', nome=f'Produto de teste {i:05d}',
                 qtd_estoque=random.randint(0, 200), qtd_prateleira=random.randint(0, 50),
                 preco_custo=5.0, preco_venda=8.0, validade=hoje + timedelta(days=random.randint(1, 365)),
                 qtd_minima=10, dias_antecedencia=7, ativo=True)
            for i in range(N_PRODUTOS)
        ])
        db.session.commit()
        total = Produto.query.count()

    cliente = app.test_client()
    cliente.post('/auth/login', data={'login': 'dono', 'senha': 'senha123'})

    tempos = []
    for codigo in (f'789{random.randrange(N_PRODUTOS):010d}' for _ in range(N_LEITURAS)):
        inicio = time.perf_counter()
        resp = cliente.post('/produtos/buscar', data={'codigo_barras': codigo}, follow_redirects=True)
        tempos.append((time.perf_counter() - inicio) * 1000)
        assert resp.status_code == 200 and codigo.encode() in resp.data, f'ficha errada para {codigo}'

    inicio = time.perf_counter()
    assert cliente.get('/produtos/lista?page=500').status_code == 200
    pagina_500 = (time.perf_counter() - inicio) * 1000

    acima = sum(t > LIMITE_MS for t in tempos)
    print(f'Produtos no banco: {total}')
    print(f'{N_LEITURAS} leituras: média {statistics.mean(tempos):.0f} ms, '
          f'máximo {max(tempos):.0f} ms, mínimo {min(tempos):.0f} ms')
    print(f'Página 500 da listagem: {pagina_500:.0f} ms')
    print('CT11: PASSOU' if acima == 0 and pagina_500 <= LIMITE_MS else f'CT11: FALHOU ({acima} leituras acima de 2 s)')
    return 0 if acima == 0 and pagina_500 <= LIMITE_MS else 1


if __name__ == '__main__':
    sys.exit(main())
