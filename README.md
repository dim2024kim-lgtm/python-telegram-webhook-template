# python-telegram-webhook-template

A minimal, production-ready Telegram bot template using Flask webhooks.
One file, ~150 lines, ready to deploy in a single Docker container.

**No polling. No middleware. No magic.** Just a webhook endpoint that
receives Telegram updates, dispatches commands, and replies through the
Bot API.

## Why this template

Most Telegram bot tutorials use `python-telegram-bot` library with polling.
That works, but:

- Polling burns server cycles whether or not anyone is messaging
- Library abstractions hide what's actually happening (you can't easily debug what bytes go where)
- Many tutorials skip production concerns (auth, IPv6 quirks, Docker, healthcheck)

This template goes the other way: **smallest viable webhook server**, with
production hardening, no extra dependencies.

Use it as:
- Starting point for your own bot
- Reference for understanding how webhooks actually work
- Single-file project you can read in 10 minutes

## Features

- ✅ **Webhook-based** — Telegram pushes updates to your server, you don't poll
- ✅ **Single-user mode** — restrict to one chat_id via env var (perfect for personal bots)
- ✅ **Multi-user mode** — set chat_id to `0` to accept anyone
- ✅ **Command dispatcher** — register handlers in a simple dict
- ✅ **Markdown fallback** — auto-retries as plain text if Markdown parsing fails
- ✅ **Message truncation** — respects Telegram's 4096-char limit
- ✅ **Healthcheck endpoint** — `/health` for Docker / Kubernetes probes
- ✅ **IPv6 workaround** — forces IPv4 outbound (avoids "Network is unreachable" on some hosts)
- ✅ **Docker-ready** — `docker compose up -d` and you're live
- ✅ **MIT licensed** — fork it, modify it, ship it

## Quick start (5 minutes)

### 1. Get a bot token

Message [@BotFather](https://t.me/BotFather) in Telegram:

```
/newbot
```

Follow the prompts. Save the token (looks like `123456789:ABC...`).

### 2. Clone and configure

```bash
git clone https://github.com/dim2024kim-lgtm/python-telegram-webhook-template.git
cd python-telegram-webhook-template
cp .env.example .env
```

Edit `.env`:

```
TG_BOT_TOKEN=your_token_from_botfather
TG_AUTHORIZED_CHAT_ID=0  # 0 for multi-user, or your chat_id from @userinfobot
```

### 3. Run

```bash
docker compose up -d
```

The bot is now listening on `localhost:5000`. To verify:

```bash
curl http://localhost:5000/health
# {"status":"ok","service":"telegram-bot","mode":"multi-user"}
```

### 4. Expose to the internet

Telegram needs a public HTTPS endpoint to push updates to. Two common
options:

**Option A — nginx reverse proxy with Let's Encrypt:**

```nginx
server {
    server_name your-bot.example.com;
    listen 443 ssl;
    # ssl_certificate ... (use certbot)

    location /webhook {
        proxy_pass http://127.0.0.1:5000/webhook;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

**Option B — Cloudflare Tunnel (no public IP needed):**

```bash
cloudflared tunnel --url http://localhost:5000
```

### 5. Register the webhook with Telegram

```bash
curl -X POST "https://api.telegram.org/bot<YOUR_TOKEN>/setWebhook" \
     -d "url=https://your-bot.example.com/webhook"
```

Telegram will reply `{"ok":true,"result":true}` and start delivering
updates. Try messaging your bot — you should see a reply.

## Adding your own commands

Open `bot.py` and add a handler:

```python
def handle_weather(chat_id: int, args: str) -> str:
    # args is everything after the command, e.g. "/weather Moscow" → args="Moscow"
    if not args:
        return "Usage: /weather <city>"
    # ... your logic here ...
    return f"Weather in {args}: sunny, 22°C"


# Register it
COMMANDS["/weather"] = handle_weather
```

That's it. Handlers receive `(chat_id, args)` and return a string. The
dispatcher takes care of parsing and replying.

For richer bots, you can:

- Return tuples of `(text, parse_mode)` if you want HTML instead of Markdown
- Use `send_message()` directly inside a handler for multi-message replies
- Add async background tasks (Telegram doesn't care if you reply later, as long as you return 200 to the webhook fast)

## File structure

```
.
├── bot.py                # The entire bot (~150 lines)
├── requirements.txt      # flask + requests
├── Dockerfile            # python:3.12-slim
├── docker-compose.yml    # one-command deploy
├── .env.example          # template for credentials
├── .gitignore            # secrets, Python, IDE files
├── LICENSE               # MIT
└── README.md             # you are here
```

## Production checklist

- [ ] Use HTTPS for the webhook URL (Telegram requires it)
- [ ] Set `TG_AUTHORIZED_CHAT_ID` if you want a single-user bot
- [ ] Put a reverse proxy in front (nginx, Caddy, Traefik) — don't expose Flask directly
- [ ] Use a secret webhook path if you want extra security (rename `/webhook` to something unguessable)
- [ ] Set up log rotation (Docker compose config has 10MB × 3 files default)
- [ ] Consider gunicorn instead of Flask dev server for high traffic

For a personal bot (single user, low traffic), the default config is fine.

## Common issues

**"Network is unreachable" when sending replies.**
This happens when the container resolves `api.telegram.org` to IPv6 but
has only IPv4 outbound. The template includes a workaround (forces IPv4
via urllib3). If you still see it, check your Docker network config.

**Webhook says "Wrong response from the webhook: 301 Moved Permanently".**
Your nginx is redirecting the webhook URL (e.g., HTTP → HTTPS or
domain-A → domain-B). Telegram doesn't follow redirects for webhooks.
Make sure the webhook URL you register goes directly to the right host.

**Bot doesn't receive any messages.**
Check `getWebhookInfo`:

```bash
curl "https://api.telegram.org/bot<YOUR_TOKEN>/getWebhookInfo"
```

Look at `last_error_date` and `last_error_message`. Common errors:
- "SSL error" — your HTTPS cert is invalid or self-signed (Telegram requires valid CA)
- "Connection timed out" — your server isn't reachable from Telegram's IPs

## License

MIT. See [LICENSE](LICENSE).

## Author

Built by [@dim2024kim-lgtm](https://github.com/dim2024kim-lgtm) — AI-augmented
developer with a production-systems background. Pair-programming with an
AI assistant to ship cleaner code faster.

If this template saved you time, a ⭐ on GitHub helps others find it.
For commercial use, custom modifications, or new bot development —
reach out via GitHub issues.
