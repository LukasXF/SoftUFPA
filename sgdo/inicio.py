"""Preparação do banco: roda na partida (local) e na primeira requisição (Vercel)."""
from .banco import conectar, criar_esquema
from .dados import popular
from .dominio import verificarPrazos


def preparar(destino):
    db = conectar(destino)
    try:
        criar_esquema(db)
        popular(db)
        verificarPrazos(db)
    finally:
        db.close()
