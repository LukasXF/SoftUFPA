"""Entrada da Vercel: toda requisição chega aqui (ver vercel.json)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sgdo.web import criar_aplicacao  # noqa: E402

# Endereço do banco (Supabase): configurado nas variáveis de ambiente do projeto na Vercel
DESTINO = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")

app = criar_aplicacao(DESTINO)
