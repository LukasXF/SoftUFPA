"""Inicia o SGDO no seu computador (SQLite local):  python iniciar.py
Use --reiniciar para apagar os dados e voltar aos documentos de exemplo."""
import argparse
import os
import sys
import webbrowser

from sgdo.inicio import preparar
from sgdo.web import criar_servidor

RAIZ = os.path.dirname(os.path.abspath(__file__))


def main():
    opcoes = argparse.ArgumentParser(description="SGDO")
    opcoes.add_argument("--porta", type=int, default=8000)
    opcoes.add_argument("--reiniciar", action="store_true", help="apaga o banco e recria os exemplos")
    opcoes.add_argument("--sem-navegador", action="store_true")
    args = opcoes.parse_args()

    caminho = os.path.join(RAIZ, "sgdo.db")
    if args.reiniciar and os.path.exists(caminho):
        try:
            os.remove(caminho)
        except PermissionError:
            sys.exit("O SGDO já está aberto em outra janela. Feche-a e tente de novo.")
    preparar(caminho)
    try:
        servidor = criar_servidor(caminho, args.porta)
    except OSError:
        sys.exit("A porta %d está ocupada. Tente: python iniciar.py --porta 8080" % args.porta)
    endereco = "http://127.0.0.1:%d" % args.porta
    print("SGDO rodando em %s  (Ctrl+C para parar)" % endereco)
    if not args.sem_navegador:
        webbrowser.open(endereco)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
