# Serviço de verificação e geração de alertas
from datetime import date
from app import db
from app.models.produto import Produto
from app.models.alerta import Alerta


def verificar_alertas():
    """
    Verifica todos os produtos e gera alertas para:
    - Produtos próximos da data de validade
    - Produtos com estoque abaixo do mínimo

    Executado diariamente pelo agendador às 06:00.
    """
    produtos = Produto.ativos().all()

    for produto in produtos:
        # Verificar validade
        if produto.proximo_validade:
            dias_restantes = (produto.validade - date.today()).days
            # Verificar se já existe um alerta recente para este produto
            alerta_existente = Alerta.query.filter_by(
                produto_id=produto.id,
                tipo='VALIDADE'
            ).order_by(Alerta.data_criacao.desc()).first()

            if not alerta_existente or alerta_existente.data_criacao.date() != date.today():
                alerta = Alerta(
                    produto_id=produto.id,
                    tipo='VALIDADE',
                    mensagem=f'O produto "{produto.nome}" (Cód: {produto.codigo_barras}) '
                             f'vence em {dias_restantes} dia(s) - Validade: {produto.validade.strftime("%d/%m/%Y")}.'
                )
                db.session.add(alerta)

        # Verificar estoque mínimo
        if produto.estoque_baixo:
            alerta_existente = Alerta.query.filter_by(
                produto_id=produto.id,
                tipo='ESTOQUE_MINIMO'
            ).order_by(Alerta.data_criacao.desc()).first()

            if not alerta_existente or alerta_existente.data_criacao.date() != date.today():
                alerta = Alerta(
                    produto_id=produto.id,
                    tipo='ESTOQUE_MINIMO',
                    mensagem=f'O produto "{produto.nome}" (Cód: {produto.codigo_barras}) '
                             f'está com estoque baixo: {produto.estoque_total} unidade(s). '
                             f'Mínimo configurado: {produto.qtd_minima}.'
                )
                db.session.add(alerta)

    db.session.commit()
