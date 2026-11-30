import os
import sqlite3
from contextlib import closing

# O arquivo do banco fica na mesma pasta do projeto
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "monitor.db")


def _conectar() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def iniciar_db() -> None:
    """Cria a tabela se ela ainda não existir."""
    with closing(_conectar()) as conn, conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS monitoramentos (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id        INTEGER NOT NULL,
                app_id         INTEGER NOT NULL,
                nome           TEXT    NOT NULL,
                ultimo_desconto INTEGER NOT NULL DEFAULT 0,
                UNIQUE (chat_id, app_id)
            )
            """
        )


def adicionar(chat_id: int, app_id: int, nome: str) -> bool:
    """Adiciona um jogo à lista do usuário. False se já estava na lista."""
    with closing(_conectar()) as conn, conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO monitoramentos (chat_id, app_id, nome) "
            "VALUES (?, ?, ?)",
            (chat_id, app_id, nome),
        )
        return cur.rowcount > 0


def listar(chat_id: int) -> list[sqlite3.Row]:
    """Jogos monitorados por um usuário, na ordem em que foram adicionados."""
    with closing(_conectar()) as conn:
        return conn.execute(
            "SELECT * FROM monitoramentos WHERE chat_id = ? ORDER BY id",
            (chat_id,),
        ).fetchall()


def remover(chat_id: int, posicao: int) -> str | None:
    """Remove o jogo na posição (1, 2, 3...) da lista. Retorna o nome ou None."""
    itens = listar(chat_id)
    if not 1 <= posicao <= len(itens):
        return None
    item = itens[posicao - 1]
    with closing(_conectar()) as conn, conn:
        conn.execute("DELETE FROM monitoramentos WHERE id = ?", (item["id"],))
    return item["nome"]


def todos(chat_id: int | None = None) -> list[sqlite3.Row]:
    """Todos os monitoramentos (ou só os de um usuário)."""
    with closing(_conectar()) as conn:
        if chat_id is None:
            return conn.execute("SELECT * FROM monitoramentos").fetchall()
        return conn.execute(
            "SELECT * FROM monitoramentos WHERE chat_id = ?", (chat_id,)
        ).fetchall()


def atualizar_desconto(registro_id: int, desconto: int) -> None:
    """Guarda o último desconto avisado, para não repetir o mesmo alerta."""
    with closing(_conectar()) as conn, conn:
        conn.execute(
            "UPDATE monitoramentos SET ultimo_desconto = ? WHERE id = ?",
            (desconto, registro_id),
        )