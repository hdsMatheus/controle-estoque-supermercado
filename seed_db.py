"""
Script para popular o banco de dados com 50 produtos de exemplo para teste.
Cria usuários, fornecedores, 50 produtos variados, movimentações e alertas.

Executar com:  python seed_db.py
"""
from collections import defaultdict
import os
import sys
import random
import secrets
from datetime import datetime, date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# No Windows, com a saída redirecionada (python seed_db.py > log.txt), o Python usa cp1252
# e quebra nos símbolos ✓ e →. Forçar UTF-8 deixa o script rodar em qualquer terminal.
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from app import create_app, db
from app.models.usuario import Usuario
from app.models.produto import Produto
from app.models.fornecedor import Fornecedor
from app.models.movimentacao import Movimentacao
from app.models.alerta import Alerta
from app.models.consentimento import Consentimento
from app.models.auditoria import Auditoria


def _usuario_de_exemplo(nome, login, perfil, email):
    """Na nuvem: reaproveita o usuário se já existir; se não, cria com senha aleatória
    (o dono define a senha em Administração > Usuários). Nada de senha conhecida no site público."""
    usuario = Usuario.query.filter_by(login=login).first()
    if usuario:
        return usuario, False
    usuario = Usuario(nome=nome, login=login, perfil=perfil, email=email, ativo=True)
    usuario.set_password(secrets.token_urlsafe(24))
    return usuario, True


def seed(nuvem=False):
    app = create_app(os.getenv('FLASK_CONFIG', 'development'))

    with app.app_context():
        print("=" * 60)
        print("  SEED DO BANCO DE DADOS - SUPERMERCADOS BH (50 produtos)")
        print("=" * 60)

        # --nuvem: roda no início do servidor e só popula um banco sem produtos,
        # mantendo os usuários e a auditoria que já existem.
        if nuvem:
            if Produto.query.count() > 0:
                print("   Já existem produtos no banco; nada a fazer.")
                return
            dono_existente = Usuario.query.filter_by(perfil='DONO', ativo=True).order_by(Usuario.id).first()
            if not dono_existente:
                print("   Ainda não há conta de dono; crie no site e reinicie para popular.")
                return

        # -------------------------------------------------------
        # Limpar dados antigos
        # -------------------------------------------------------
        print("\n[1/7] Limpando dados antigos...")
        Alerta.query.delete()
        Movimentacao.query.delete()
        if not nuvem:
            Auditoria.query.delete()
            Consentimento.query.delete()
        db.session.execute(db.text("DELETE FROM fornecedor_produto"))
        Fornecedor.query.delete()
        Produto.query.delete()
        if not nuvem:
            Usuario.query.delete()
        db.session.commit()
        print("   ✓ Tabelas limpas com sucesso.")

        # -------------------------------------------------------
        # Criar Usuários
        # -------------------------------------------------------
        print("\n[2/7] Criando usuários...")
        if nuvem:
            dono = dono_existente
            gerente, novo_g = _usuario_de_exemplo('Carlos Silva', 'carlos.gerente', 'GERENTE',
                                                  'carlos@supermercadosbh.com.br')
            funcionario, novo_f = _usuario_de_exemplo('Ana Souza', 'ana.func', 'FUNCIONARIO',
                                                      'ana@supermercadosbh.com.br')
            novos = [u for u, novo in ((gerente, novo_g), (funcionario, novo_f)) if novo]
            db.session.add_all(novos)
            db.session.commit()
            for u in novos:
                db.session.add(Consentimento(
                    usuario_id=u.id, tipo='CADASTRO_SISTEMA',
                    detalhes='Consentimento registrado no seed de dados de exemplo.'
                ))
            db.session.commit()
            print(f"   ✓ Dono: {dono.login}; gerente e funcionário de exemplo sem senha conhecida")
        else:
            dono, gerente, funcionario = _usuarios_locais()

        _popular(dono, gerente, funcionario, nuvem)


def _usuarios_locais():
    """Usuários do banco de exemplo local, com a senha conhecida 123456."""
    if True:
        dono = Usuario(nome='Matheus Henrique', login='admin', perfil='DONO',
                       email='admin@supermercadosbh.com.br', ativo=True)
        dono.set_password('123456')

        gerente = Usuario(nome='Carlos Silva', login='carlos.gerente', perfil='GERENTE',
                          email='carlos@supermercadosbh.com.br', ativo=True)
        gerente.set_password('123456')

        funcionario = Usuario(nome='Ana Souza', login='ana.func', perfil='FUNCIONARIO',
                              email='ana@supermercadosbh.com.br', ativo=True)
        funcionario.set_password('123456')

        db.session.add_all([dono, gerente, funcionario])
        db.session.commit()
        print("   ✓ admin / 123456 (Dono)")
        print("   ✓ carlos.gerente / 123456 (Gerente)")
        print("   ✓ ana.func / 123456 (Funcionário)")

        for u in [dono, gerente, funcionario]:
            db.session.add(Consentimento(
                usuario_id=u.id, tipo='CADASTRO_SISTEMA',
                detalhes='Consentimento registrado no seed de dados de teste.'
            ))
        db.session.commit()
        return dono, gerente, funcionario


def _popular(dono, gerente, funcionario, nuvem):
    """Fornecedores, 50 produtos com foto, movimentações e alertas."""
    if True:
        # -------------------------------------------------------
        # Criar Fornecedores
        # -------------------------------------------------------
        print("\n[3/7] Criando fornecedores...")
        fornecedores = [
            Fornecedor(nome='Distribuidora Alimentos MG Ltda.',
                       contato='(31) 3333-4444 / vendas@distribuidoramg.com.br'),
            Fornecedor(nome='Atacadão BH Distribuidora',
                       contato='(31) 2222-8888 / comercial@atacadaobh.com.br'),
            Fornecedor(nome='Laticínios Itambé S/A',
                       contato='(31) 3500-1000 / pedidos@itambe.com.br'),
            Fornecedor(nome='Nestlé Brasil Ltda.',
                       contato='(11) 2246-5000 / vendas@nestle.com.br'),
            Fornecedor(nome='Ambev S/A',
                       contato='(11) 2122-1200 / comercial@ambev.com.br'),
            Fornecedor(nome='BRF S/A (Sadia/Perdigão)',
                       contato='(11) 2322-5000 / pedidos@brf.com.br'),
            Fornecedor(nome='P&G Brasil',
                       contato='(11) 3566-1000 / vendas@pg.com.br'),
            Fornecedor(nome='Unilever Brasil',
                       contato='(11) 3566-2000 / comercial@unilever.com.br'),
        ]
        db.session.add_all(fornecedores)
        db.session.commit()
        for f in fornecedores:
            print(f"   ✓ {f.nome}")

        # -------------------------------------------------------
        # 50 Produtos
        # -------------------------------------------------------
        print("\n[4/7] Criando 50 produtos de teste...")
        hoje = date.today()
        FOTOS = defaultdict(lambda: None)  # substituído abaixo pelas fotos de app/static/img/produtos

        produtos_data = [
            # --- BEBIDAS ---
            dict(codigo_barras='7896089012019', nome='Café Pilão Torrado e Moído 500g',
                 foto_path=FOTOS['cafe'], qtd_estoque=45, qtd_prateleira=18,
                 preco_custo=9.50, preco_venda=14.99,
                 validade=hoje + timedelta(days=120), qtd_minima=10, dias_antecedencia=7),

            dict(codigo_barras='7891910000197', nome='Café Melitta Tradicional 500g',
                 foto_path=FOTOS['cafe'], qtd_estoque=38, qtd_prateleira=15,
                 preco_custo=10.20, preco_venda=15.99,
                 validade=hoje + timedelta(days=90), qtd_minima=10, dias_antecedencia=7),

            dict(codigo_barras='7891991010856', nome='Refrigerante Coca-Cola 2L',
                 foto_path=None, qtd_estoque=120, qtd_prateleira=40,
                 preco_custo=5.50, preco_venda=9.49,
                 validade=hoje + timedelta(days=180), qtd_minima=30, dias_antecedencia=7),

            dict(codigo_barras='7891991010863', nome='Refrigerante Guaraná Antarctica 2L',
                 foto_path=None, qtd_estoque=95, qtd_prateleira=30,
                 preco_custo=4.80, preco_venda=7.99,
                 validade=hoje + timedelta(days=150), qtd_minima=25, dias_antecedencia=7),

            dict(codigo_barras='7891000100103', nome='Suco Del Valle Uva 1L',
                 foto_path=None, qtd_estoque=3, qtd_prateleira=2,
                 preco_custo=4.50, preco_venda=8.29,
                 validade=hoje + timedelta(days=60), qtd_minima=15, dias_antecedencia=7),

            dict(codigo_barras='7891149101009', nome='Cerveja Brahma Lata 350ml',
                 foto_path=None, qtd_estoque=200, qtd_prateleira=48,
                 preco_custo=2.10, preco_venda=3.99,
                 validade=hoje + timedelta(days=120), qtd_minima=50, dias_antecedencia=14),

            dict(codigo_barras='7896045504510', nome='Água Mineral Crystal 1.5L',
                 foto_path=None, qtd_estoque=150, qtd_prateleira=60,
                 preco_custo=1.20, preco_venda=2.99,
                 validade=hoje + timedelta(days=365), qtd_minima=40, dias_antecedencia=30),

            # --- LATICÍNIOS ---
            dict(codigo_barras='7896051128014', nome='Leite Integral Itambé UHT 1L',
                 foto_path=FOTOS['leite'], qtd_estoque=80, qtd_prateleira=35,
                 preco_custo=3.80, preco_venda=6.29,
                 validade=hoje + timedelta(days=3), qtd_minima=20, dias_antecedencia=7),

            dict(codigo_barras='7891025110118', nome='Leite Condensado Moça 395g',
                 foto_path=None, qtd_estoque=55, qtd_prateleira=20,
                 preco_custo=4.90, preco_venda=7.99,
                 validade=hoje + timedelta(days=240), qtd_minima=12, dias_antecedencia=14),

            dict(codigo_barras='7891025104704', nome='Creme de Leite Nestlé 200g',
                 foto_path=None, qtd_estoque=42, qtd_prateleira=18,
                 preco_custo=2.80, preco_venda=4.99,
                 validade=hoje + timedelta(days=5), qtd_minima=10, dias_antecedencia=7),

            dict(codigo_barras='7891515901011', nome='Iogurte Danone Morango 900g',
                 foto_path=None, qtd_estoque=25, qtd_prateleira=12,
                 preco_custo=6.50, preco_venda=10.99,
                 validade=hoje + timedelta(days=15), qtd_minima=8, dias_antecedencia=5),

            dict(codigo_barras='7896286600019', nome='Queijo Muçarela Presidente kg',
                 foto_path=None, qtd_estoque=18, qtd_prateleira=6,
                 preco_custo=28.00, preco_venda=44.90,
                 validade=hoje + timedelta(days=20), qtd_minima=5, dias_antecedencia=7),

            dict(codigo_barras='7891025700012', nome='Manteiga Aviação 200g',
                 foto_path=None, qtd_estoque=30, qtd_prateleira=10,
                 preco_custo=7.90, preco_venda=12.49,
                 validade=hoje + timedelta(days=45), qtd_minima=8, dias_antecedencia=7),

            dict(codigo_barras='7896256600124', nome='Requeijão Catupiry 200g',
                 foto_path=None, qtd_estoque=2, qtd_prateleira=1,
                 preco_custo=6.80, preco_venda=11.99,
                 validade=hoje + timedelta(days=4), qtd_minima=8, dias_antecedencia=5),

            # --- CEREAIS / GRÃOS ---
            dict(codigo_barras='7893500018018', nome='Arroz Branco Tio João 5kg Tipo 1',
                 foto_path=FOTOS['arroz'], qtd_estoque=3, qtd_prateleira=2,
                 preco_custo=18.90, preco_venda=27.49,
                 validade=hoje + timedelta(days=200), qtd_minima=15, dias_antecedencia=7),

            dict(codigo_barras='7891107101621', nome='Feijão Carioca Camil 1kg',
                 foto_path=None, qtd_estoque=50, qtd_prateleira=20,
                 preco_custo=6.90, preco_venda=9.99,
                 validade=hoje + timedelta(days=180), qtd_minima=15, dias_antecedencia=14),

            dict(codigo_barras='7896004400013', nome='Macarrão Espaguete Barilla 500g',
                 foto_path=None, qtd_estoque=70, qtd_prateleira=25,
                 preco_custo=5.80, preco_venda=8.99,
                 validade=hoje + timedelta(days=365), qtd_minima=20, dias_antecedencia=30),

            dict(codigo_barras='7896022204068', nome='Farinha de Trigo Dona Benta 1kg',
                 foto_path=None, qtd_estoque=35, qtd_prateleira=12,
                 preco_custo=4.20, preco_venda=6.99,
                 validade=hoje + timedelta(days=150), qtd_minima=10, dias_antecedencia=14),

            dict(codigo_barras='7891048044506', nome='Aveia Quaker Flocos 450g',
                 foto_path=None, qtd_estoque=22, qtd_prateleira=8,
                 preco_custo=5.60, preco_venda=9.49,
                 validade=hoje + timedelta(days=210), qtd_minima=6, dias_antecedencia=14),

            dict(codigo_barras='7891234560011', nome='Fubá Mimoso Yoki 500g',
                 foto_path=None, qtd_estoque=28, qtd_prateleira=10,
                 preco_custo=2.90, preco_venda=4.79,
                 validade=hoje + timedelta(days=240), qtd_minima=8, dias_antecedencia=14),

            # --- AÇÚCAR / ÓLEO / TEMPEROS ---
            dict(codigo_barras='7896065840127', nome='Açúcar Cristal União 1kg',
                 foto_path=None, qtd_estoque=1, qtd_prateleira=1,
                 preco_custo=3.20, preco_venda=5.79,
                 validade=hoje + timedelta(days=2), qtd_minima=10, dias_antecedencia=5),

            dict(codigo_barras='7891080400087', nome='Óleo de Soja Liza 900ml',
                 foto_path=None, qtd_estoque=60, qtd_prateleira=22,
                 preco_custo=5.90, preco_venda=9.49,
                 validade=hoje + timedelta(days=300), qtd_minima=8, dias_antecedencia=7),

            dict(codigo_barras='7891132001101', nome='Sal Refinado Cisne 1kg',
                 foto_path=None, qtd_estoque=40, qtd_prateleira=15,
                 preco_custo=1.50, preco_venda=2.99,
                 validade=hoje + timedelta(days=730), qtd_minima=10, dias_antecedencia=30),

            dict(codigo_barras='7896036093016', nome='Vinagre de Maçã Castelo 750ml',
                 foto_path=None, qtd_estoque=18, qtd_prateleira=6,
                 preco_custo=3.80, preco_venda=6.49,
                 validade=hoje + timedelta(days=365), qtd_minima=5, dias_antecedencia=30),

            dict(codigo_barras='7891000053508', nome='Azeite de Oliva Gallo 500ml',
                 foto_path=None, qtd_estoque=15, qtd_prateleira=6,
                 preco_custo=19.90, preco_venda=32.99,
                 validade=hoje + timedelta(days=270), qtd_minima=5, dias_antecedencia=14),

            dict(codigo_barras='7896102500110', nome='Molho de Tomate Heinz 340g',
                 foto_path=None, qtd_estoque=45, qtd_prateleira=18,
                 preco_custo=3.90, preco_venda=6.99,
                 validade=hoje + timedelta(days=180), qtd_minima=12, dias_antecedencia=14),

            dict(codigo_barras='7891000315507', nome='Ketchup Hellmanns 380g',
                 foto_path=None, qtd_estoque=30, qtd_prateleira=12,
                 preco_custo=5.20, preco_venda=8.99,
                 validade=hoje + timedelta(days=210), qtd_minima=8, dias_antecedencia=14),

            dict(codigo_barras='7891000315606', nome='Maionese Hellmanns 500g',
                 foto_path=None, qtd_estoque=4, qtd_prateleira=2,
                 preco_custo=6.50, preco_venda=10.99,
                 validade=hoje + timedelta(days=6), qtd_minima=10, dias_antecedencia=7),

            # --- ENLATADOS / CONSERVAS ---
            dict(codigo_barras='7891167011014', nome='Milho Verde Predilecta 200g',
                 foto_path=None, qtd_estoque=55, qtd_prateleira=20,
                 preco_custo=2.80, preco_venda=4.99,
                 validade=hoje + timedelta(days=540), qtd_minima=12, dias_antecedencia=30),

            dict(codigo_barras='7891167011021', nome='Ervilha em Conserva Predilecta 200g',
                 foto_path=None, qtd_estoque=48, qtd_prateleira=18,
                 preco_custo=2.90, preco_venda=5.29,
                 validade=hoje + timedelta(days=480), qtd_minima=12, dias_antecedencia=30),

            dict(codigo_barras='7891000062203', nome='Atum Sólido Coqueiro 170g',
                 foto_path=None, qtd_estoque=20, qtd_prateleira=8,
                 preco_custo=7.90, preco_venda=12.99,
                 validade=hoje + timedelta(days=365), qtd_minima=6, dias_antecedencia=30),

            dict(codigo_barras='7896024761149', nome='Sardinha Gomes da Costa 125g',
                 foto_path=None, qtd_estoque=35, qtd_prateleira=12,
                 preco_custo=4.50, preco_venda=7.49,
                 validade=hoje + timedelta(days=1), qtd_minima=8, dias_antecedencia=7),

            # --- BISCOITOS / DOCES ---
            dict(codigo_barras='7896058200010', nome='Biscoito Maizena Vitarella 400g',
                 foto_path=None, qtd_estoque=40, qtd_prateleira=15,
                 preco_custo=3.50, preco_venda=5.99,
                 validade=hoje + timedelta(days=120), qtd_minima=10, dias_antecedencia=14),

            dict(codigo_barras='7622300862169', nome='Biscoito Oreo Original 144g',
                 foto_path=None, qtd_estoque=30, qtd_prateleira=12,
                 preco_custo=3.90, preco_venda=6.99,
                 validade=hoje + timedelta(days=90), qtd_minima=8, dias_antecedencia=7),

            dict(codigo_barras='7891000305102', nome='Achocolatado Nescau 400g',
                 foto_path=None, qtd_estoque=50, qtd_prateleira=18,
                 preco_custo=6.80, preco_venda=11.49,
                 validade=hoje + timedelta(days=240), qtd_minima=12, dias_antecedencia=14),

            dict(codigo_barras='7891025108702', nome='Chocolate Nestlé ao Leite 90g',
                 foto_path=None, qtd_estoque=60, qtd_prateleira=24,
                 preco_custo=4.50, preco_venda=7.99,
                 validade=hoje + timedelta(days=180), qtd_minima=15, dias_antecedencia=14),

            dict(codigo_barras='7896019607018', nome='Goiabada Predilecta 600g',
                 foto_path=None, qtd_estoque=15, qtd_prateleira=5,
                 preco_custo=5.50, preco_venda=9.49,
                 validade=hoje + timedelta(days=300), qtd_minima=4, dias_antecedencia=14),

            # --- FRIOS / EMBUTIDOS ---
            dict(codigo_barras='7891515412011', nome='Presunto Cozido Sadia Fatiado 200g',
                 foto_path=None, qtd_estoque=12, qtd_prateleira=6,
                 preco_custo=7.50, preco_venda=12.99,
                 validade=hoje + timedelta(days=8), qtd_minima=5, dias_antecedencia=5),

            dict(codigo_barras='7891515780012', nome='Salsicha Hot Dog Perdigão 500g',
                 foto_path=None, qtd_estoque=25, qtd_prateleira=10,
                 preco_custo=5.90, preco_venda=9.99,
                 validade=hoje + timedelta(days=25), qtd_minima=8, dias_antecedencia=7),

            dict(codigo_barras='7891515580019', nome='Linguiça Toscana Sadia 1kg',
                 foto_path=None, qtd_estoque=1, qtd_prateleira=0,
                 preco_custo=15.90, preco_venda=26.99,
                 validade=hoje + timedelta(days=10), qtd_minima=5, dias_antecedencia=5),

            # --- HIGIENE PESSOAL ---
            dict(codigo_barras='7891024132104', nome='Sabonete Dove Original 90g',
                 foto_path=None, qtd_estoque=80, qtd_prateleira=30,
                 preco_custo=2.80, preco_venda=4.99,
                 validade=hoje + timedelta(days=730), qtd_minima=20, dias_antecedencia=30),

            dict(codigo_barras='7891150026698', nome='Shampoo Pantene Restauração 400ml',
                 foto_path=None, qtd_estoque=22, qtd_prateleira=8,
                 preco_custo=12.90, preco_venda=21.99,
                 validade=hoje + timedelta(days=540), qtd_minima=6, dias_antecedencia=30),

            dict(codigo_barras='7891029090112', nome='Creme Dental Colgate Total 90g',
                 foto_path=None, qtd_estoque=65, qtd_prateleira=25,
                 preco_custo=5.20, preco_venda=8.99,
                 validade=hoje + timedelta(days=480), qtd_minima=15, dias_antecedencia=30),

            dict(codigo_barras='7896007542505', nome='Papel Higiênico Neve 30m 4un',
                 foto_path=None, qtd_estoque=100, qtd_prateleira=35,
                 preco_custo=5.90, preco_venda=9.99,
                 validade=hoje + timedelta(days=1095), qtd_minima=25, dias_antecedencia=30),

            # --- LIMPEZA ---
            dict(codigo_barras='7891022100136', nome='Detergente Ypê Neutro 500ml',
                 foto_path=None, qtd_estoque=90, qtd_prateleira=30,
                 preco_custo=1.80, preco_venda=2.99,
                 validade=hoje + timedelta(days=730), qtd_minima=20, dias_antecedencia=30),

            dict(codigo_barras='7891022850024', nome='Amaciante Comfort Lavanda 2L',
                 foto_path=None, qtd_estoque=35, qtd_prateleira=10,
                 preco_custo=10.90, preco_venda=18.99,
                 validade=hoje + timedelta(days=540), qtd_minima=8, dias_antecedencia=30),

            dict(codigo_barras='7891022852028', nome='Sabão em Pó OMO 1.6kg',
                 foto_path=None, qtd_estoque=28, qtd_prateleira=10,
                 preco_custo=14.90, preco_venda=24.99,
                 validade=hoje + timedelta(days=540), qtd_minima=8, dias_antecedencia=30),

            dict(codigo_barras='7894650012345', nome='Água Sanitária Qboa 1L',
                 foto_path=None, qtd_estoque=55, qtd_prateleira=18,
                 preco_custo=2.90, preco_venda=4.99,
                 validade=hoje + timedelta(days=365), qtd_minima=12, dias_antecedencia=30),

            dict(codigo_barras='7891035600012', nome='Desinfetante Pinho Sol 500ml',
                 foto_path=None, qtd_estoque=45, qtd_prateleira=15,
                 preco_custo=4.20, preco_venda=7.49,
                 validade=hoje + timedelta(days=540), qtd_minima=10, dias_antecedencia=30),

            # --- CONGELADOS ---
            dict(codigo_barras='7891515430015', nome='Pizza Congelada Sadia Mussarela 440g',
                 foto_path=None, qtd_estoque=18, qtd_prateleira=0,
                 preco_custo=8.90, preco_venda=14.99,
                 validade=hoje + timedelta(days=60), qtd_minima=5, dias_antecedencia=7),

            dict(codigo_barras='7891515211011', nome='Nuggets Sadia Frango 300g',
                 foto_path=None, qtd_estoque=22, qtd_prateleira=0,
                 preco_custo=9.50, preco_venda=15.99,
                 validade=hoje + timedelta(days=90), qtd_minima=6, dias_antecedencia=7),

            dict(codigo_barras='7896400100114', nome='Sorvete Kibon Napolitano 2L',
                 foto_path=None, qtd_estoque=10, qtd_prateleira=0,
                 preco_custo=14.90, preco_venda=24.99,
                 validade=hoje + timedelta(days=1), qtd_minima=3, dias_antecedencia=5),
        ]

        # Foto de cada produto fica em app/static/img/produtos/<código de barras>.jpg
        pasta_fotos = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'app', 'static', 'img', 'produtos')
        for pdata in produtos_data:
            arquivo = f"{pdata['codigo_barras']}.jpg"
            existe = os.path.exists(os.path.join(pasta_fotos, arquivo))
            pdata['foto_path'] = f'img/produtos/{arquivo}' if existe else None

        produtos = []
        for pdata in produtos_data:
            p = Produto(**pdata)
            produtos.append(p)
        db.session.add_all(produtos)
        db.session.commit()

        # Contadores
        n_alerta_estoque = 0
        n_alerta_validade = 0
        n_ok = 0
        n_foto = 0
        for p in produtos:
            flags = []
            if p.estoque_baixo:
                flags.append("⚠ EST.BAIXO")
                n_alerta_estoque += 1
            if p.proximo_validade:
                flags.append("⚠ VALIDADE")
                n_alerta_validade += 1
            if not flags:
                flags.append("✓ OK")
                n_ok += 1
            foto = "📷" if p.foto_path else "—"
            if p.foto_path:
                n_foto += 1
            print(f"   {foto} {p.nome:<45} | Est: {p.estoque_total:>4} | {' | '.join(flags)}")

        print(f"\n   Resumo: {n_foto} com foto, {n_alerta_estoque} est.baixo, "
              f"{n_alerta_validade} val.próxima, {n_ok} OK")

        # -------------------------------------------------------
        # Vincular fornecedores
        # -------------------------------------------------------
        print("\n[5/7] Vinculando fornecedores...")
        # Distribute suppliers logically
        for i, p in enumerate(produtos):
            p.fornecedores.append(fornecedores[i % len(fornecedores)])
            if i % 3 == 0:
                p.fornecedores.append(fornecedores[(i + 1) % len(fornecedores)])
        db.session.commit()
        print("   ✓ Fornecedores vinculados.")

        # -------------------------------------------------------
        # Movimentações
        # -------------------------------------------------------
        print("\n[6/7] Criando movimentações de estoque...")
        movs = []
        usuarios = [dono, gerente, funcionario]
        for p in produtos:
            # Entrada inicial
            movs.append(Movimentacao(
                produto_id=p.id,
                usuario_id=random.choice(usuarios).id,
                tipo='ENTRADA',
                quantidade=random.randint(20, 100),
                data_hora=datetime.now() - timedelta(days=random.randint(7, 30))
            ))
            # 1-3 saídas
            for _ in range(random.randint(1, 3)):
                movs.append(Movimentacao(
                    produto_id=p.id,
                    usuario_id=random.choice(usuarios).id,
                    tipo='SAIDA',
                    quantidade=random.randint(1, 15),
                    data_hora=datetime.now() - timedelta(days=random.randint(0, 6),
                                                         hours=random.randint(1, 23))
                ))
        db.session.add_all(movs)
        db.session.commit()
        print(f"   ✓ {len(movs)} movimentações registradas.")

        # -------------------------------------------------------
        # Alertas
        # -------------------------------------------------------
        print("\n[7/7] Criando alertas...")
        alertas = []
        for p in produtos:
            if p.estoque_baixo:
                alertas.append(Alerta(
                    produto_id=p.id, tipo='ESTOQUE_MINIMO',
                    mensagem=f'Estoque mínimo: "{p.nome}" com {p.estoque_total} un (mín: {p.qtd_minima}). Solicitar reposição.',
                    enviado=random.choice([True, False]),
                    tentativas_envio=random.randint(1, 3),
                    data_criacao=datetime.now() - timedelta(hours=random.randint(1, 48))
                ))
            if p.proximo_validade:
                dias = (p.validade - hoje).days
                alertas.append(Alerta(
                    produto_id=p.id, tipo='VALIDADE',
                    mensagem=f'Validade próxima: "{p.nome}" vence em {dias} dias ({p.validade.strftime("%d/%m/%Y")}). Ação necessária.',
                    enviado=random.choice([True, False]),
                    tentativas_envio=random.randint(1, 2),
                    data_criacao=datetime.now() - timedelta(hours=random.randint(1, 24))
                ))
        db.session.add_all(alertas)

        db.session.add(Auditoria(
            usuario_id=dono.id, acao='SEED_DATABASE', entidade='Sistema',
            detalhes='Banco populado com 50 produtos via seed_db.py.',
            data_hora=datetime.now()
        ))
        db.session.commit()
        print(f"   ✓ {len(alertas)} alertas criados.")

        # -------------------------------------------------------
        # Resumo
        # -------------------------------------------------------
        print("\n" + "=" * 60)
        print("  SEED CONCLUÍDO — 50 PRODUTOS!")
        print("=" * 60)
        print(f"\n  Usuários: 3  |  Fornecedores: {len(fornecedores)}  |  Produtos: {len(produtos)}")
        print(f"  Movimentações: {len(movs)}  |  Alertas: {len(alertas)}")
        if not nuvem:
            print(f"\n  Logins:")
            print(f"    → admin / 123456 (Dono)")
            print(f"    → carlos.gerente / 123456 (Gerente)")
            print(f"    → ana.func / 123456 (Funcionário)")
            print(f"\n  Execute 'python run.py' e acesse http://localhost:5000")
        print("=" * 60)


if __name__ == '__main__':
    seed(nuvem='--nuvem' in sys.argv)
