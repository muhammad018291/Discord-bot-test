import os, discord, aiohttp
from aiohttp import web

MODEL = "gemini-3.5-flash-lite"

async def home(request):
    return web.Response(text="Bot is alive!")

class MyBot(discord.Client):
    async def setup_hook(self):
        self.session = aiohttp.ClientSession()
        app = web.Application()
        app.router.add_get("/", home)
        runner = web.AppRunner(app)
        await runner.setup()
        port = int(os.environ.get("PORT", 10000))
        await web.TCPSite(runner, "0.0.0.0", port).start()

    async def ask_ai(self, prompt):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
        headers = {"x-goog-api-key": os.environ["GEMINI_API_KEY"]}
        body = {"contents": [{"parts": [{"text": prompt}]}]}
        async with self.session.post(url, headers=headers, json=body) as r:
            data = await r.json()
        try:
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError):
            return "AI error: " + str(data.get("error", {}).get("message", "no response"))

intents = discord.Intents.default()
intents.message_content = True
client = MyBot(intents=intents)

@client.event
async def on_ready():
    print(f"Logged in as {client.user}")

@client.event
async def on_message(msg):
    if msg.author.bot:
        return
    if msg.content == "!ping":
        await msg.channel.send("pong 🏓")
        return

    # Reply with AI when mentioned or when using !ask
    prompt = None
    if client.user in msg.mentions:
        prompt = msg.content.replace(f"<@{client.user.id}>", "").strip()
    elif msg.content.startswith("!ask "):
        prompt = msg.content[5:].strip()

    if prompt:
        async with msg.channel.typing():
            reply = await client.ask_ai(prompt)
        await msg.reply(reply[:2000])

client.run(os.environ["DISCORD_TOKEN"])
