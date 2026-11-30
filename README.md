# Bot de Telegram para monitoramento de promoções de jogos da Steam

Projeto Integrador – Laboratório de Programação (UNISA)
Curso: Análise e Desenvolvimento de Sistemas · Autor: Saulo da Cunha Costa Junior (RA 6035931)

Bot para o Telegram, escrito em Python, que mostra as promoções da loja brasileira da Steam e avisa
o usuário quando um jogo que ele acompanha entra em promoção. Os jogos monitorados ficam guardados
em um banco de dados SQLite.

> O desenvolvimento contou com o apoio do assistente de inteligência artificial Claude (Anthropic)
> na escrita e na depuração do código. As decisões de projeto e os testes foram feitos pelo autor.

## Comandos

| Comando | O que faz |
|---|---|
| `/start` | Apresenta o bot e a lista de comandos |
| `/promos` | Mostra as 10 maiores promoções da Steam no momento |
| `/monitorar <jogo>` | Procura o jogo pelo nome e passa a monitorá-lo |
| `/lista` | Mostra os jogos que você monitora |
| `/parar <número>` | Para de monitorar o jogo da posição indicada na `/lista` |
| `/verificar` | Confere agora os seus jogos e avisa se houver promoção |

Além dos comandos, o bot verifica os preços sozinho a cada 30 minutos (configurável) e envia um
aviso quando um jogo monitorado entra em promoção, sem repetir o mesmo aviso.

## Estrutura do projeto

```
main.py            # comandos do Telegram, formatação das mensagens e tarefa agendada
steam.py           # consultas à API pública da loja da Steam
database.py        # acesso ao banco SQLite (jogos monitorados por usuário)
requirements.txt   # bibliotecas necessárias
.env.example       # modelo do arquivo de configuração (sem o token)
.gitignore         # impede o envio de .env, banco de dados e cache
```

## Como executar

Requisitos: Python 3.10 ou superior e uma conta no Telegram.

**1. Criar o seu bot e obter o token**

1. No Telegram, abra o `@BotFather` e envie `/newbot`.
2. Escolha um nome e um usuário (terminado em `bot`).
3. Copie o token que o BotFather enviar.

**2. Baixar o projeto e instalar as bibliotecas**

```bash
git clone https://github.com/saulocunhacj/bot-promocoes-steam.git
cd bot-promocoes-steam
python -m pip install -r requirements.txt
```

**3. Configurar o token**

Copie o arquivo `.env.example` para `.env` e cole o token do seu bot:

```
TELEGRAM_TOKEN=123456789:ABCdef...
```

No Windows (PowerShell): `copy .env.example .env`. No Linux/macOS: `cp .env.example .env`.

**4. Rodar**

```bash
python main.py
```

O terminal fica parado, e isso é o esperado: o bot está ligado. Abra o seu bot no Telegram, clique em
**Iniciar** e teste os comandos. Para parar, use `Ctrl+C`.

O arquivo do banco de dados (`monitor.db`) é criado automaticamente na primeira execução.

## Observações

- O bot só responde enquanto o programa estiver em execução no computador.
- A API da Steam usada (`featuredcategories`, `storesearch` e `appdetails`) é pública, mas não é
  documentada oficialmente e pode mudar sem aviso.
- O comando `/monitorar` usa o primeiro resultado da busca da Steam; confira o jogo na `/lista`.
- Se o Python usado for muito recente (por exemplo, 3.14) e aparecer o erro
  `There is no current event loop`, atualize a biblioteca:
  `python -m pip install --upgrade "python-telegram-bot[job-queue]"`.
- Em redes com IPv6 instável, o código já força conexões IPv4 com o Telegram.

## Tecnologias

Python · python-telegram-bot · requests · httpx · python-dotenv · SQLite (sqlite3)
