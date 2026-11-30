# -*- coding: utf-8 -*-
"""Job de verificação diária de alertas via APScheduler."""

from flask import current_app
from app.services.alerta_service import executar_verificacao_diaria


def job_verificacao_diaria():
    """
    Job executado diariamente pelo APScheduler.
    Verifica validade de produtos e estoque mínimo,
    criando alertas quando necessário.
    """
    try:
        # Obter a aplicação Flask do contexto atual
        app = current_app._get_current_object()
        with app.app_context():
            executar_verificacao_diaria()
            print('[JOB] Verificação diária concluída com sucesso.')
    except RuntimeError:
        # Caso não exista contexto (APScheduler rodando fora do request)
        # Importar a função de criação da app para obter o contexto
        try:
            from app import create_app
            app = create_app()
            with app.app_context():
                executar_verificacao_diaria()
                print('[JOB] Verificação diária concluída com sucesso (contexto criado).')
        except Exception as e:
            print(f'[JOB] Erro na verificação diária (criação de contexto): {e}')
    except Exception as e:
        print(f'[JOB] Erro na verificação diária: {e}')
