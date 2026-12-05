import os, io, random, discord, aiohttp
from PIL import Image, ImageDraw, ImageFilter
from discord import app_commands
from aiohttp import web

MODEL = "gemini-3.5-flash-lite"

async def home(request):
    return web.Response(text="Bot is alive!")


class MyBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True  # needed for @mention replies
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        self.session = aiohttp.ClientSession()

        # Keep-alive web server for Render
        app = web.Application()
        app.router.add_get("/", home)
        runner = web.AppRunner(app)
        await runner.setup()
        port = int(os.environ.get("PORT", 10000))
        await web.TCPSite(runner, "0.0.0.0", port).start()

        # Sync slash commands. If GUILD_ID is set, they show up instantly in that server.
        guild_id = os.environ.get("GUILD_ID")
        if guild_id:
            guild = discord.Object(id=int(guild_id))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()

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


client = MyBot()


@client.event
async def on_ready():
    print(f"Logged in as {client.user}")


# ---------- Slash commands ----------

@client.tree.command(name="ping", description="Check if the bot is alive")
async def ping(interaction: discord.Interaction):
    ms = round(client.latency * 1000)
    await interaction.response.send_message(f"pong 🏓 ({ms}ms)")


@client.tree.command(name="ask", description="Ask the AI anything")
@app_commands.describe(question="What do you want to ask?")
async def ask(interaction: discord.Interaction, question: str):
    await interaction.response.defer()  # AI can take more than 3 seconds
    reply = await client.ask_ai(question)
    await interaction.followup.send(reply[:2000])


@client.tree.command(name="joke", description="Get a random AI-made joke")
async def joke(interaction: discord.Interaction):
    await interaction.response.defer()
    reply = await client.ask_ai("Tell me one short, funny, clean joke. Just the joke.")
    await interaction.followup.send(reply[:2000])


@client.tree.command(name="roll", description="Roll a dice")
@app_commands.describe(sides="Number of sides (default 6)")
async def roll(interaction: discord.Interaction, sides: app_commands.Range[int, 2, 1000] = 6):
    await interaction.response.send_message(f"🎲 You rolled a **{random.randint(1, sides)}** (d{sides})")


@client.tree.command(name="coinflip", description="Flip a coin")
async def coinflip(interaction: discord.Interaction):
    await interaction.response.send_message(f"🪙 {random.choice(['Heads', 'Tails'])}!")


@client.tree.command(name="8ball", description="Ask the magic 8-ball")
@app_commands.describe(question="Your yes/no question")
async def eightball(interaction: discord.Interaction, question: str):
    answers = [
        "Yes, definitely.", "It is certain.", "Most likely.", "Looks good.",
        "Ask again later.", "Cannot predict now.", "Don't count on it.",
        "My sources say no.", "Very doubtful.", "No way.",
    ]
    await interaction.response.send_message(f"🎱 **{question}**\n{random.choice(answers)}")


@client.tree.command(name="userinfo", description="Show info about a user")
@app_commands.describe(user="The user (defaults to you)")
async def userinfo(interaction: discord.Interaction, user: discord.User = None):
    user = user or interaction.user
    embed = discord.Embed(title=str(user), color=discord.Color.blurple())
    embed.set_thumbnail(url=user.display_avatar.url)
    embed.add_field(name="ID", value=user.id, inline=False)
    embed.add_field(name="Account created", value=discord.utils.format_dt(user.created_at, "D"), inline=False)
    await interaction.response.send_message(embed=embed)


@client.tree.command(name="serverinfo", description="Show info about this server")
@app_commands.guild_only()
async def serverinfo(interaction: discord.Interaction):
    g = interaction.guild
    embed = discord.Embed(title=g.name, color=discord.Color.blurple())
    if g.icon:
        embed.set_thumbnail(url=g.icon.url)
    embed.add_field(name="Members", value=g.member_count)
    embed.add_field(name="Created", value=discord.utils.format_dt(g.created_at, "D"))
    await interaction.response.send_message(embed=embed)


@client.tree.command(name="help", description="Show all commands")
async def help_cmd(interaction: discord.Interaction):
    embed = discord.Embed(title="Commands", color=discord.Color.blurple())
    embed.add_field(name="🤖 AI", value="`/ask` ask anything\n`/joke` random joke", inline=False)
    embed.add_field(name="🎮 Fun", value="`/roll` dice\n`/coinflip` flip a coin\n`/8ball` magic 8-ball\n`/tictactoe` glass tic tac toe", inline=False)
    embed.add_field(name="ℹ️ Info", value="`/ping` bot latency\n`/userinfo` user details\n`/serverinfo` server details", inline=False)
    embed.set_footer(text="You can also @mention me to chat.")
    await interaction.response.send_message(embed=embed)


# ---------- Tic Tac Toe (glass UI) ----------

SIZE, CELL, GAP, MARGIN = 600, 160, 20, 40
LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
X_COLOR = (255, 95, 150, 255)
O_COLOR = (90, 225, 255, 255)


def cell_box(i):
    r, c = divmod(i, 3)
    x = MARGIN + c * (CELL + GAP)
    y = MARGIN + r * (CELL + GAP)
    return (x, y, x + CELL, y + CELL)


def with_glow(img, layer, radius=12):
    img = Image.alpha_composite(img, layer.filter(ImageFilter.GaussianBlur(radius)))
    return Image.alpha_composite(img, layer)


def render_board(board, win_line=None):
    # Colorful blurred background
    bg = Image.new("RGB", (SIZE, SIZE), (18, 14, 46))
    d = ImageDraw.Draw(bg)
    d.ellipse((-120, -120, 340, 340), fill=(130, 70, 255))
    d.ellipse((300, 280, 760, 740), fill=(0, 160, 255))
    d.ellipse((280, -160, 640, 160), fill=(255, 70, 170))
    d.ellipse((-100, 400, 220, 720), fill=(0, 220, 180))
    img = bg.filter(ImageFilter.GaussianBlur(80)).convert("RGBA")

    # Frosted glass cells
    panel = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    pd = ImageDraw.Draw(panel)
    for i in range(9):
        x0, y0, x1, y1 = cell_box(i)
        pd.rounded_rectangle((x0, y0, x1, y1), radius=28, fill=(255, 255, 255, 38),
                             outline=(255, 255, 255, 120), width=2)
        pd.rounded_rectangle((x0 + 5, y0 + 5, x1 - 5, y0 + CELL // 2), radius=24,
                             fill=(255, 255, 255, 22))
    img = Image.alpha_composite(img, panel)

    # X and O marks with a neon glow
    pad, w = 44, 14
    for i, mark in enumerate(board):
        if not mark:
            continue
        x0, y0, x1, y1 = cell_box(i)
        layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        if mark == "X":
            ld.line((x0 + pad, y0 + pad, x1 - pad, y1 - pad), fill=X_COLOR, width=w)
            ld.line((x0 + pad, y1 - pad, x1 - pad, y0 + pad), fill=X_COLOR, width=w)
        else:
            ld.ellipse((x0 + pad, y0 + pad, x1 - pad, y1 - pad), outline=O_COLOR, width=w)
        img = with_glow(img, layer)

    # Winning line
    if win_line:
        a, b = cell_box(win_line[0]), cell_box(win_line[2])
        ca = ((a[0] + a[2]) // 2, (a[1] + a[3]) // 2)
        cb = ((b[0] + b[2]) // 2, (b[1] + b[3]) // 2)
        layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
        ImageDraw.Draw(layer).line((*ca, *cb), fill=(255, 255, 255, 255), width=10)
        img = with_glow(img, layer, 10)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG")
    buf.seek(0)
    return buf


def check(board):
    for a, b, c in LINES:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a], (a, b, c)
    return None, None


def bot_move(board):
    empty = [i for i in range(9) if board[i] is None]
    if random.random() < 0.2:  # sometimes plays randomly so it's beatable
        return random.choice(empty)
    for mark in ("O", "X"):  # win first, then block
        for line in LINES:
            vals = [board[i] for i in line]
            if vals.count(mark) == 2 and vals.count(None) == 1:
                return line[vals.index(None)]
    if 4 in empty:
        return 4
    corners = [i for i in (0, 2, 6, 8) if i in empty]
    return random.choice(corners or empty)


class Cell(discord.ui.Button):
    def __init__(self, i):
        super().__init__(label="·", style=discord.ButtonStyle.secondary, row=i // 3)
        self.i = i

    async def callback(self, interaction: discord.Interaction):
        await self.view.play(interaction, self.i)


class TicTacToe(discord.ui.View):
    def __init__(self, p1, p2=None):
        super().__init__(timeout=300)
        self.players = {"X": p1, "O": p2}  # p2 None = playing the bot
        self.board = [None] * 9
        self.turn = "X"
        self.winner = None
        self.line = None
        self.over = False
        self.message = None
        for i in range(9):
            self.add_item(Cell(i))

    def name(self, mark):
        p = self.players[mark]
        return p.display_name if p else "Bot"

    def place(self, i):
        self.board[i] = self.turn
        self.winner, self.line = check(self.board)
        if self.winner or None not in self.board:
            self.over = True
        else:
            self.turn = "O" if self.turn == "X" else "X"

    def sync_buttons(self):
        for b in self.children:
            m = self.board[b.i]
            if m:
                b.label = m
                b.style = discord.ButtonStyle.danger if m == "X" else discord.ButtonStyle.primary
                b.disabled = True
            else:
                b.disabled = self.over

    def make_embed(self):
        if self.winner:
            title, color = f"🏆 {self.name(self.winner)} wins!", discord.Color.gold()
        elif self.over:
            title, color = "🤝 It's a draw!", discord.Color.light_grey()
        else:
            icon = "❌" if self.turn == "X" else "⭕"
            title, color = f"{icon} {self.name(self.turn)}'s turn", discord.Color.from_rgb(150, 110, 255)
        e = discord.Embed(title=title, color=color,
                          description=f"❌ **{self.name('X')}**  vs  ⭕ **{self.name('O')}**")
        e.set_image(url="attachment://board.png")
        return e

    def make_file(self):
        return discord.File(render_board(self.board, self.line), filename="board.png")

    async def play(self, interaction: discord.Interaction, i):
        current = self.players[self.turn]
        if current and interaction.user.id != current.id:
            await interaction.response.send_message("It's not your turn!", ephemeral=True)
            return
        self.place(i)
        if not self.over and self.players[self.turn] is None:
            self.place(bot_move(self.board))
        self.sync_buttons()
        await interaction.response.edit_message(
            embed=self.make_embed(), attachments=[self.make_file()], view=self)
        if self.over:
            self.stop()

    async def on_timeout(self):
        for b in self.children:
            b.disabled = True
        if self.message:
            await self.message.edit(view=self)


@client.tree.command(name="tictactoe", description="Play tic tac toe against a friend or the bot")
@app_commands.describe(opponent="Who to play against (leave empty to play the bot)")
async def tictactoe(interaction: discord.Interaction, opponent: discord.User = None):
    if opponent and (opponent.bot or opponent.id == interaction.user.id):
        await interaction.response.send_message(
            "Pick another person, or leave it empty to play the bot.", ephemeral=True)
        return
    view = TicTacToe(interaction.user, opponent)
    view.sync_buttons()
    await interaction.response.send_message(embed=view.make_embed(), file=view.make_file(), view=view)
    view.message = await interaction.original_response()


# ---------- @mention still works ----------

@client.event
async def on_message(msg):
    if msg.author.bot:
        return
    if client.user in msg.mentions:
        prompt = msg.content.replace(f"<@{client.user.id}>", "").strip()
        if not prompt:
            await msg.reply("Hey! Use `/help` to see what I can do.")
            return
        async with msg.channel.typing():
            reply = await client.ask_ai(prompt)
        await msg.reply(reply[:2000])


client.run(os.environ["DISCORD_TOKEN"])
