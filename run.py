# Ponto de entrada do aplicativo de controle de estoque
#
#   python run.py            -> só neste computador: http://localhost:5000
#   python run.py --celular  -> também na rede local, com HTTPS, para usar a câmera do celular
import os
import socket
import sys

from app import create_app

app = create_app(os.getenv('FLASK_CONFIG', 'development'))


def ip_na_rede():
    """IP deste computador no Wi-Fi/rede local (sem enviar nada para fora)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))  # UDP não manda pacote; só escolhe a interface
        return s.getsockname()[0]
    except OSError:
        return '127.0.0.1'
    finally:
        s.close()


if __name__ == '__main__':
    porta = int(os.getenv('PORT', 5000))

    if '--celular' in sys.argv:
        # O navegador do celular só libera a câmera em páginas HTTPS. O certificado
        # 'adhoc' é gerado na hora e não é de uma autoridade, então o celular mostra
        # "conexão não segura" na primeira vez: toque em Avançado > Continuar.
        print('\n  Abra no celular (mesmo Wi-Fi):  https://%s:%d' % (ip_na_rede(), porta))
        print('  Neste computador:               https://localhost:%d\n' % porta)
        app.run(host='0.0.0.0', port=porta, ssl_context='adhoc', debug=False)
    else:
        app.run(port=porta, debug=True)
