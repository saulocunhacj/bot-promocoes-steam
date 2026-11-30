import os
import html
import asyncio
import logging

import httpx
import requests
from dotenv import load_dotenv
from telegram import Update, LinkPreviewOptions
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.request import HTTPXRequest

import database as db
from steam import buscar_promocoes, buscar_jogo, preco_atual, link_jogo

load_dotenv()
TOKEN = os.getenv("TELEGRAM_TOKEN")
# De quantos em quantos minutos o bot verifica os preços sozinho
INTERVALO_MINUTOS = int(os.getenv("INTERVALO_MINUTOS", "30"))

SEM_PREVIEW = LinkPreviewOptions(is_disabled=True)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
# Evita logar a URL completa (que contém o token) a cada requisição
logging.getLogger("httpx").setLevel(logging.WARNING)


def criar_request() -> HTTPXRequest:
    """Cria uma conexão que usa apenas IPv4 e tem timeouts maiores."""
    return HTTPXRequest(
        connect_timeout=30,
        read_timeout=30,
        write_timeout=30,
        pool_timeout=30,
        httpx_kwargs={
            "transport": httpx.AsyncHTTPTransport(local_address="0.0.0.0")
        },
    )


# ----------------------------------------------------------------- comandos

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Bot de promoções da Steam online! 🎮\n\n"
        "Comandos:\n"
        "/promos - melhores promoções agora\n"
        "/monitorar <jogo> - avisa quando o jogo entrar em promoção\n"
        "/lista - jogos que você está monitorando\n"
        "/parar <número> - para de monitorar um jogo da lista\n"
        "/verificar - checa agora os seus jogos monitorados"
    )


async def promos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔎 Buscando promoções na Steam...")

    try:
        # requests é síncrono; to_thread evita travar o bot enquanto espera
        jogos = await asyncio.to_thread(buscar_promocoes, 10)
    except requests.RequestException:
        logging.exception("Falha ao consultar a Steam")
        await update.message.reply_text(
            "😕 Não consegui falar com a Steam agora. Tente de novo em instantes."
        )
        return

    if not jogos:
        await update.message.reply_text("Nenhuma promoção encontrada no momento.")
        return

    linhas = ["🔥 <b>Promoções na Steam agora</b>\n"]
    for j in jogos:
        nome = html.escape(j["nome"])
        linhas.append(
            f"🎮 <a href=\"{j['link']}\">{nome}</a>\n"
            f"   <b>-{j['desconto']}%</b>  "
            f"<s>{j['preco_original']}</s> → <b>{j['preco_final']}</b>\n"
        )

    await update.message.reply_text(
        "\n".join(linhas),
        parse_mode=ParseMode.HTML,
        link_preview_options=SEM_PREVIEW,
    )


async def monitorar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    termo = " ".join(context.args).strip()
    if not termo:
        await update.message.reply_text(
            "Use assim: /monitorar <nome do jogo>\nExemplo: /monitorar Hollow Knight"
        )
        return

    try:
        jogo = await asyncio.to_thread(buscar_jogo, termo)
    except requests.RequestException:
        logging.exception("Falha ao buscar jogo")
        await update.message.reply_text(
            "😕 Não consegui falar com a Steam agora. Tente de novo em instantes."
        )
        return

    if jogo is None:
        await update.message.reply_text(f"Não encontrei nenhum jogo para “{termo}”.")
        return

    novo = db.adicionar(update.effective_chat.id, jogo["id"], jogo["nome"])
    nome = html.escape(jogo["nome"])

    if novo:
        texto = (
            f"✅ Monitorando <a href=\"{link_jogo(jogo['id'])}\">{nome}</a>.\n"
            "Eu aviso quando ele entrar em promoção. "
            "Use /verificar para checar agora."
        )
    else:
        texto = f"Você já está monitorando <b>{nome}</b>."

    await update.message.reply_text(
        texto, parse_mode=ParseMode.HTML, link_preview_options=SEM_PREVIEW
    )


async def lista(update: Update, context: ContextTypes.DEFAULT_TYPE):
    itens = db.listar(update.effective_chat.id)
    if not itens:
        await update.message.reply_text(
            "Você ainda não monitora nenhum jogo.\nUse /monitorar <jogo>."
        )
        return

    linhas = ["📋 <b>Jogos que você monitora</b>\n"]
    for i, item in enumerate(itens, start=1):
        nome = html.escape(item["nome"])
        linhas.append(f"{i}. <a href=\"{link_jogo(item['app_id'])}\">{nome}</a>")
    linhas.append("\nPara remover: /parar &lt;número&gt;")

    await update.message.reply_text(
        "\n".join(linhas),
        parse_mode=ParseMode.HTML,
        link_preview_options=SEM_PREVIEW,
    )


async def parar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text(
            "Use assim: /parar <número>\nVeja os números com /lista."
        )
        return

    nome = db.remover(update.effective_chat.id, int(context.args[0]))
    if nome is None:
        await update.message.reply_text("Número inválido. Veja a lista com /lista.")
    else:
        await update.message.reply_text(f"🗑️ Parei de monitorar “{nome}”.")


async def verificar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not db.todos(update.effective_chat.id):
        await update.message.reply_text(
            "Você não monitora nenhum jogo ainda. Use /monitorar <jogo>."
        )
        return

    await update.message.reply_text("🔎 Verificando seus jogos...")
    enviados = await checar(context.bot, update.effective_chat.id)
    if enviados == 0:
        await update.message.reply_text(
            "Nenhuma novidade: nenhum dos seus jogos entrou em promoção "
            "desde o último aviso."
        )


# --------------------------------------------------- verificação de preços

async def checar(bot, chat_id: int | None = None) -> int:
    """Confere os preços e avisa quem monitora jogos em promoção.

    Se chat_id for informado, confere só os jogos desse usuário.
    Retorna quantos avisos foram enviados.
    """
    registros = db.todos(chat_id)
    precos = {}  # cache: cada jogo é consultado uma vez só por rodada
    enviados = 0

    for reg in registros:
        app_id = reg["app_id"]

        if app_id not in precos:
            try:
                precos[app_id] = await asyncio.to_thread(preco_atual, app_id)
            except requests.RequestException:
                logging.exception("Falha ao consultar preço do app %s", app_id)
                precos[app_id] = None
            await asyncio.sleep(1)  # pausa curta para não sobrecarregar a Steam

        info = precos[app_id]
        if info is None:
            continue

        desconto = info["desconto"]

        if desconto > 0 and desconto != reg["ultimo_desconto"]:
            nome = html.escape(reg["nome"])
            texto = (
                "🔔 <b>Promoção!</b>\n\n"
                f"🎮 <a href=\"{link_jogo(app_id)}\">{nome}</a>\n"
                f"<b>-{desconto}%</b>  <s>{info['preco_original']}</s> → "
                f"<b>{info['preco_final']}</b>"
            )
            try:
                await bot.send_message(
                    chat_id=reg["chat_id"],
                    text=texto,
                    parse_mode=ParseMode.HTML,
                    link_preview_options=SEM_PREVIEW,
                )
            except TelegramError:
                logging.exception("Não consegui avisar o chat %s", reg["chat_id"])
                continue

            db.atualizar_desconto(reg["id"], desconto)
            enviados += 1

        elif desconto == 0 and reg["ultimo_desconto"] != 0:
            # A promoção acabou: zera, para avisar de novo na próxima
            db.atualizar_desconto(reg["id"], 0)

    return enviados


async def job_verificar(context: ContextTypes.DEFAULT_TYPE):
    """Tarefa automática, chamada pelo JobQueue."""
    logging.info("Verificação automática de preços...")
    enviados = await checar(context.bot)
    logging.info("Verificação concluída: %s aviso(s) enviado(s).", enviados)


async def tratar_erros(update: object, context: ContextTypes.DEFAULT_TYPE):
    logging.error("Erro no bot:", exc_info=context.error)


# --------------------------------------------------------------------- main

def main():
    if not TOKEN:
        raise SystemExit("ERRO: TELEGRAM_TOKEN não encontrado no .env")

    db.iniciar_db()

    # Garante que existe um event loop (necessário em Python 3.14)
    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())

    app = (
        Application.builder()
        .token(TOKEN)
        .request(criar_request())                # envio de mensagens
        .get_updates_request(criar_request())    # recebimento de mensagens
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("promos", promos))
    app.add_handler(CommandHandler("monitorar", monitorar))
    app.add_handler(CommandHandler("lista", lista))
    app.add_handler(CommandHandler("parar", parar))
    app.add_handler(CommandHandler("verificar", verificar))
    app.add_error_handler(tratar_erros)

    if app.job_queue is None:
        print('AVISO: JobQueue indisponível. Rode: python -m pip install "python-telegram-bot[job-queue]"')
    else:
        app.job_queue.run_repeating(
            job_verificar, interval=INTERVALO_MINUTOS * 60, first=60
        )

    print(f"Bot iniciado (verificação automática a cada {INTERVALO_MINUTOS} min).")
    print("Pressione Ctrl+C para parar.")
    app.run_polling()


if __name__ == "__main__":
    main()