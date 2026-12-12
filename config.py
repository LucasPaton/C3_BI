"""Conexão com o PostgreSQL lida das variáveis DB_* (ou do arquivo .env, se existir).

Os valores padrão são os do .env.example: postgres:postgres@localhost:5432/dw_covid.
"""

import os
from pathlib import Path

from sqlalchemy.engine import URL

PADRAO = {"DB_HOST": "localhost", "DB_PORT": "5432", "DB_NAME": "dw_covid",
          "DB_USER": "postgres", "DB_PASS": "postgres"}


def _ler_env(caminho: Path = Path(__file__).with_name(".env")) -> None:
    """Carrega CHAVE=valor do .env sem sobrescrever variáveis já definidas no ambiente."""
    if not caminho.exists():
        return
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if linha and not linha.startswith("#") and "=" in linha:
            chave, valor = linha.split("=", 1)
            os.environ.setdefault(chave.strip(), valor.strip().strip("'\""))


def config_db() -> dict:
    """Valores de conexão: ambiente > .env > padrão."""
    _ler_env()
    return {k: os.environ.get(k, v) for k, v in PADRAO.items()}


def database_url() -> URL:
    """URL SQLAlchemy (psycopg2) com a senha escapada corretamente."""
    c = config_db()
    return URL.create("postgresql+psycopg2", username=c["DB_USER"], password=c["DB_PASS"],
                      host=c["DB_HOST"], port=int(c["DB_PORT"]), database=c["DB_NAME"])


if __name__ == "__main__":
    os.environ["DB_PASS"] = "s3nh@:com/símbolos"
    url = database_url()
    assert url.password == "s3nh@:com/símbolos" and url.database == config_db()["DB_NAME"]
    print("ok:", url.render_as_string(hide_password=True))
