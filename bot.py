import os, discord
from aiohttp import web

async def home(request):
    return web.Response(text="Bot is alive!")

class MyBot(discord.Client):
    async def setup_hook(self):
        app = web.Application()
        app.router.add_get("/", home)
        runner = web.AppRunner(app)
        await runner.setup()
        port = int(os.environ.get("PORT", 10000))
        await web.TCPSite(runner, "0.0.0.0", port).start()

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

client.run(os.environ["DISCORD_TOKEN"])
