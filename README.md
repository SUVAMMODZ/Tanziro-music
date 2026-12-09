# Music Aura Bot

Telegram VC Player Bot — group/channel ke voice chat mein audio play karta hai.

## Features
- `/play <chat_link>` — audio file par reply karke play
- `/play <chat_link> <audio_url>` — direct URL se play
- `/stop <chat_link>` — audio band + VC leave
- Stream end hone par auto leave

## Environment Variables (Render Dashboard mein set karein)

| Key | Description |
|-----|-------------|
| `API_ID` | my.telegram.org se |
| `API_HASH` | my.telegram.org se |
| `BOT_TOKEN` | BotFather se |
| `SESSION_STRING` | Assistant user ka Pyrogram session |

## Render.com Deploy Steps

1. GitHub par ye repo push karein (`.env` **exclude**).
2. Render → **New +** → **Web Service** → repo select.
3. **Runtime:** `Docker` select karein.
4. **Environment** tab mein 4 variables add karein.
5. **Create Web Service** → 3–5 min build.

## Important Rules
- Voice chat pehle se start hona chahiye.
- Assistant account group/channel ka **member** hona chahiye.
- Private `+invite` link support nahi hai — public username ya numeric ID use karein.
