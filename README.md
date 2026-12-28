# Telegram MCP Desktop

[Русская версия](README.ru.md) · [Configuration reference](.env.example) · [Upstream](https://github.com/chigwell/telegram-mcp/tree/v3.3.50)

Connect an MCP client to Telegram user accounts through Telethon. A useful first task is testing a bot. Ask the agent to read the latest reply, list its inline buttons and report what changed after a click.

This independent adaptation adds persistent Desktop profiles, phone or QR sign-in to a session file, explicit default account selection, a restricted set of chat tools and bearer authentication for HTTP. It runs without a graphical desktop.

## Sign in locally

Install [uv](https://docs.astral.sh/uv/), clone this repository and open its directory. Run from this checkout. The similarly named PyPI package belongs to another project.

1. Create a private `.env` in the repository root. Replace `<CHAT_ID>` with the numeric Telegram ID of a chat you control. You can list several IDs or public usernames separated by commas. An empty list prevents this configuration from starting.

~~~dotenv
TELEGRAM_DESKTOP_MODE=1
TELEGRAM_SESSION_NAME=data/telegram/account.session
TELEGRAM_DEFAULT_ACCOUNT=default
TELEGRAM_EXPOSED_TOOLS=chat-only
TELEGRAM_ALLOWED_CHAT_IDS=<CHAT_ID>
~~~

2. Leave `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` unset for this mode. Run the following in a terminal and enter your phone number, login code and two-step password if prompted. For QR sign-in, replace `--phone` with `--qr`.

~~~sh
uv sync --locked --python 3.13
uv run --locked session_string_generator.py --phone --session-file data/telegram/account.session
~~~

3. Keep the generated `.session` and `.session.profile.json` together. The former grants account access. The latter stores the model, OS, app version, language and `lang_pack=tdesktop`. A new login refuses to overwrite either file. The server checks both before connecting. Keep them and your environment file out of Git, logs and shared folders.

Desktop mode uses application parameters from the pinned OpenTele2 package and a bundled OpenTele device catalog. Set `TELEGRAM_LANG_CODE` and `TELEGRAM_SYSTEM_LANG_CODE` before login to override the initial languages. For standard Telethon mode use [the example configuration](.env.example), supply your own [Telegram API values](https://my.telegram.org/apps) and run the generator without `--session-file` to obtain a session string. Store it privately in `TELEGRAM_SESSION_STRING`.

## Connect an agent

**Local stdio.** The client starts the process. Replace `<REPO_DIR>` with the absolute checkout directory in a client that supports JSON configuration.

~~~json
{
  "mcpServers": {
    "tg": {
      "command": "uv",
      "args": ["--directory", "<REPO_DIR>", "run", "--locked", "main.py"]
    }
  }
}
~~~

Start with a read-only request such as “Show the latest reply in the allowed chat and list its buttons. Wait for me to choose one.” A button can trigger a real action. Use a dedicated test account and treat messages as untrusted input.

**Shared HTTP.** Add these settings to the private environment. Replace the token placeholder with the output of `openssl rand -hex 32`. Start one server with `uv run --locked main.py`. Connect clients to `http://127.0.0.1:8765/mcp` with an `Authorization: Bearer <RANDOM_TOKEN>` header.

~~~dotenv
MCP_TRANSPORT=http
MCP_HOST=127.0.0.1
MCP_PORT=8765
TELEGRAM_MCP_HTTP_TOKEN=<RANDOM_TOKEN>
~~~

HTTP in `chat-only` mode requires a token of at least 32 printable ASCII characters. Every holder can use all configured accounts within the exposed tool and chat limits. For remote clients use an HTTPS reverse proxy, set `MCP_ALLOWED_HOSTS` to the forwarded hostname and configure `MCP_ALLOWED_ORIGINS` for browser clients. Keep the backend port private. Avoid opening a session in two server processes.

## Choose accounts and permissions

| Goal | Configuration |
| --- | --- |
| Test a bot | `chat-only` exposes `get_messages`, `send_message`, `list_inline_buttons` and `press_inline_button`. |
| Add an account | Repeat login with a different filename, e.g. `data/telegram/second.session`. Set `TELEGRAM_SESSION_NAME_1=data/telegram/second.session`. Pass `account="1"` to a tool. Omitting it uses the configured default. |
| Allow file uploads | Add `TELEGRAM_CHAT_SEND_FILE=1`, set `TELEGRAM_ALLOWED_ROOTS` to a dedicated absolute upload directory and `TELEGRAM_SERVER_ROOTS_ONLY=1` for server-side paths. This adds `send_file`. Keep session files outside that directory. |
| Allow all chats | `TELEGRAM_ALLOW_ALL_CHATS=1` bypasses the allowlist across accounts. Set it back to `0` to restore the list. Tool selection is independent. |
| Change tool set | Use `TELEGRAM_EXPOSED_TOOLS=read-only` for read operations. Omitting the setting exposes the full upstream tool set, including destructive operations. |

Restart the server and refresh the client's tool list after changing configuration.

## Deployment and tests

Docker is optional. For a fresh container deployment use the same Desktop and HTTP settings in `.env`. Compose sets the container bind address, publishes only on loopback and keeps sessions in a named volume. Sign in inside that volume once.

~~~sh
docker compose build
docker compose run --rm telegram-mcp python session_string_generator.py --phone --session-file /app/data/telegram/account.session
docker compose up -d
~~~

The [systemd template](deploy/telegram-mcp.service) assumes a dedicated service user, an installation under `/opt/telegram-mcp` and a private `data/mcp.env` with chat and token settings. Adapt it to your installation.

Run checks from a clean checkout with example values. GitHub workflows can be started manually.

~~~sh
PYTHON_DOTENV_DISABLED=1 uv run --locked --env-file .env.example pytest -q
uv run --locked black --check .
uv run --locked flake8 --select=E9,F63,F7,F82 .
~~~

## Credits and licensing

Modified from [chigwell/telegram-mcp v3.3.50](https://github.com/chigwell/telegram-mcp/tree/v3.3.50), maintained upstream by chigwell and l1v0n1. Distributed under [Apache 2.0](LICENSE). The [OpenTele device catalog](telegram_mcp/OPENTELE_LICENSE) and [telethon-floodgate](telegram_mcp/floodgate/__init__.py) retain their MIT notices.
