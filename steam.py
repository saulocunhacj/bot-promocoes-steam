import requests

URL_FEATURED = "https://store.steampowered.com/api/featuredcategories/"
URL_BUSCA = "https://store.steampowered.com/api/storesearch/"
URL_DETALHES = "https://store.steampowered.com/api/appdetails"
TIMEOUT = 20
HEADERS = {"User-Agent": "Mozilla/5.0 (bot-promo-steam)"}


def formatar_preco(centavos: int, moeda: str = "BRL") -> str:
    """Converte centavos (ex: 5999) em 'R$ 59,99'."""
    valor = f"{centavos / 100:.2f}".replace(".", ",")
    simbolo = "R$" if moeda == "BRL" else moeda
    return f"{simbolo} {valor}"


def link_jogo(app_id: int) -> str:
    return f"https://store.steampowered.com/app/{app_id}"


def buscar_promocoes(limite: int = 10) -> list[dict]:
    """Busca jogos em promoção na Steam (loja do Brasil, em português).

    Retorna uma lista de dicts com: id, nome, desconto, preco_original,
    preco_final, link.
    Levanta requests.RequestException se a Steam não responder.
    """
    resposta = requests.get(
        URL_FEATURED,
        params={"cc": "br", "l": "portuguese"},
        timeout=TIMEOUT,
        headers=HEADERS,
    )
    resposta.raise_for_status()
    dados = resposta.json()

    itens = dados.get("specials", {}).get("items", [])
    promocoes = []

    for item in itens:
        desconto = item.get("discount_percent", 0)
        if desconto <= 0:
            continue

        moeda = item.get("currency", "BRL")
        promocoes.append(
            {
                "id": item["id"],
                "nome": item.get("name", "Sem nome"),
                "desconto": desconto,
                "preco_original": formatar_preco(item.get("original_price", 0), moeda),
                "preco_final": formatar_preco(item.get("final_price", 0), moeda),
                "link": link_jogo(item["id"]),
            }
        )

    # Maiores descontos primeiro
    promocoes.sort(key=lambda j: j["desconto"], reverse=True)
    return promocoes[:limite]


def buscar_jogo(termo: str) -> dict | None:
    """Procura um jogo pelo nome. Retorna {'id', 'nome'} ou None se não achar."""
    resposta = requests.get(
        URL_BUSCA,
        params={"term": termo, "cc": "br", "l": "portuguese"},
        timeout=TIMEOUT,
        headers=HEADERS,
    )
    resposta.raise_for_status()
    itens = resposta.json().get("items", [])
    if not itens:
        return None
    return {"id": itens[0]["id"], "nome": itens[0]["name"]}


def preco_atual(app_id: int) -> dict | None:
    """Preço atual de um jogo na loja do Brasil.

    Retorna {'desconto', 'preco_original', 'preco_final'} ou None se o jogo
    não tem preço (gratuito, não lançado ou indisponível).
    """
    resposta = requests.get(
        URL_DETALHES,
        params={
            "appids": app_id,
            "cc": "br",
            "l": "portuguese",
            "filters": "price_overview",
        },
        timeout=TIMEOUT,
        headers=HEADERS,
    )
    resposta.raise_for_status()

    bloco = resposta.json().get(str(app_id), {})
    if not bloco.get("success"):
        return None

    dados = bloco.get("data")
    # Jogos gratuitos/sem preço vêm com data vazio (lista), não dict
    if not isinstance(dados, dict):
        return None

    po = dados.get("price_overview")
    if not po:
        return None

    moeda = po.get("currency", "BRL")
    return {
        "desconto": po.get("discount_percent", 0),
        "preco_original": formatar_preco(po.get("initial", 0), moeda),
        "preco_final": formatar_preco(po.get("final", 0), moeda),
    }