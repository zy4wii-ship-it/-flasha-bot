import os
import random
import sqlite3
from datetime import datetime, timedelta, timezone
import discord
from discord.ext import commands

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

conn = sqlite3.connect("server_bot.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    balance INTEGER DEFAULT 0,
    xp INTEGER DEFAULT 0,
    streak INTEGER DEFAULT 0,
    weekly_xp INTEGER DEFAULT 0,
    last_daily TEXT,
    last_message_day TEXT
)
""")
conn.commit()

DAILY_AMOUNT = 500
DROP_EVERY_N_MESSAGES = 35
DROP_REWARD_MIN = 200
DROP_REWARD_MAX = 1000

message_counter = 0
active_drop_claimable = False
active_drop_amount = 0


def ensure_user(user_id: int):
    cursor.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
    conn.commit()


def get_user(user_id: int):
    ensure_user(user_id)
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    return cursor.fetchone()


class DropView(discord.ui.View):
    def __init__(self, amount: int):
        super().__init__(timeout=120)
        self.amount = amount

    @discord.ui.button(label="التقاط الدروب / Claim Drop", style=discord.ButtonStyle.success)
    async def claim(self, interaction: discord.Interaction, button: discord.ui.Button):
        global active_drop_claimable, active_drop_amount
        if not active_drop_claimable:
            await interaction.response.send_message("راح عليك الدروب، غيرك التقطه!", ephemeral=True)
            return

        active_drop_claimable = False
        reward = active_drop_amount
        active_drop_amount = 0

        ensure_user(interaction.user.id)
        cursor.execute(
            "UPDATE users SET balance = balance + ? WHERE user_id = ?",
            (reward, interaction.user.id)
        )
        conn.commit()

        button.disabled = True
        button.label = f"تم الالتقاط بواسطة {interaction.user.display_name}"
        await interaction.message.edit(view=self)
        await interaction.response.send_message(
            f"مبروك {interaction.user.mention}! التقطت الدروب وحصلت على **{reward}**."
        )


@bot.event
async def on_ready():
    print(f"البوت شغال باسم: {bot.user}")


@bot.event
async def on_message(message: discord.Message):
    global message_counter, active_drop_claimable, active_drop_amount

    if message.author.bot or not message.guild:
        return

    ensure_user(message.author.id)
    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")
    yesterday_str = (now - timedelta(days=1)).strftime("%Y-%m-%d")

    row = get_user(message.author.id)
    streak = row[3]
    last_msg_day = row[6]

    if last_msg_day != today_str:
        if last_msg_day == yesterday_str:
            new_streak = streak + 1
        else:
            new_streak = 1
        cursor.execute(
            "UPDATE users SET streak = ?, last_message_day = ? WHERE user_id = ?",
            (new_streak, today_str, message.author.id)
        )

    xp_gain = random.randint(5, 15)
    cursor.execute(
        "UPDATE users SET xp = xp + ?, weekly_xp = weekly_xp + ? WHERE user_id = ?",
        (xp_gain, xp_gain, message.author.id)
    )
    conn.commit()

    message_counter += 1
    if message_counter >= DROP_EVERY_N_MESSAGES and not active_drop_claimable:
        message_counter = 0
        active_drop_claimable = True
        active_drop_amount = random.randint(DROP_REWARD_MIN, DROP_REWARD_MAX)
        view = DropView(active_drop_amount)
        await message.channel.send(
            f"**دروب مفاجئ!** أول من يضغط الزر بيأخذ **{active_drop_amount}**.",
            view=view
        )

    content = message.content.strip()
    if not content.startswith("!"):
        parts = content.split()
        first_word = parts[0].lower()
        all_aliases = {
            "كشف", "فلوسي", "رصيدي", "balance", "bal",
            "راتب", "معاشي", "يومي", "daily",
            "تحويل", "حول", "transfer",
            "ستريك", "ستريكي", "streak",
            "رانك", "مستواي", "لفلي", "rank",
            "توب", "topweek",
            "الاغنياء", "الأغنياء", "هوامير", "rich", "toprich"
        }
        if first_word in all_aliases:
            message.content = "!" + content

    await bot.process_commands(message)


@bot.command(name="كشف", aliases=["فلوسي", "رصيدي", "balance", "bal"])
async def balance_cmd(ctx: commands.Context, member: discord.Member = None):
    target = member or ctx.author
    row = get_user(target.id)
    bal = row[1]
    await ctx.send(f"رصيد **{target.display_name}**: **{bal}**")


@bot.command(name="راتب", aliases=["معاشي", "يومي", "daily"])
async def daily_cmd(ctx: commands.Context):
    row = get_user(ctx.author.id)
    last_daily_str = row[5]
    now = datetime.now(timezone.utc)

    if last_daily_str:
        last_daily = datetime.fromisoformat(last_daily_str)
        remaining = timedelta(hours=24) - (now - last_daily)
        if remaining.total_seconds() > 0:
            hours = int(remaining.total_seconds() // 3600)
            minutes = int((remaining.total_seconds() % 3600) // 60)
            await ctx.send(f"استلمت راتبك اليومي، باقي لك **{hours} ساعة و {minutes} دقيقة**.")
            return

    cursor.execute(
        "UPDATE users SET balance = balance + ?, last_daily = ? WHERE user_id = ?",
        (DAILY_AMOUNT, now.isoformat(), ctx.author.id)
    )
    conn.commit()
    await ctx.send(f"تم صرف راتبك اليومي بقيمة **{DAILY_AMOUNT}**!")


@bot.command(name="تحويل", aliases=["حول", "transfer"])
async def transfer_cmd(ctx: commands.Context, member: discord.Member = None, amount: int = 0):
    if not member or amount <= 0 or member.bot or member.id == ctx.author.id:
        await ctx.send("الاستخدام الصحيح: `تحويل @العضو 100` أو `transfer @user 100`")
        return

    row = get_user(ctx.author.id)
    ensure_user(member.id)
    sender_bal = row[1]

    if sender_bal < amount:
        await ctx.send("رصيدك الحالي غير كافٍ لإتمام التحويل.")
        return

    cursor.execute("UPDATE users SET balance = balance - ? WHERE user_id = ?", (amount, ctx.author.id))
    cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, member.id))
    conn.commit()

    await ctx.send(f"تم تحويل **{amount}** من {ctx.author.mention} إلى {member.mention}.")


@bot.command(name="ستريك", aliases=["ستريكي", "streak"])
async def streak_cmd(ctx: commands.Context, member: discord.Member = None):
    target = member or ctx.author
    row = get_user(target.id)
    await ctx.send(f"ستريك **{target.display_name}**: **{row[3]}** يوم.")


@bot.command(name="رانك", aliases=["مستواي", "لفلي", "rank"])
async def rank_cmd(ctx: commands.Context, member: discord.Member = None):
    target = member or ctx.author
    row = get_user(target.id)
    xp = row[2]
    streak = row[3]
    level = (xp // 100) + 1
    await ctx.send(
        f"**رانك {target.display_name}**\n"
        f"اللفل: **{level}** | نقاط التفاعل: **{xp}** | الستريك: **{streak}** يوم"
    )


@bot.command(name="توب", aliases=["topweek"])
async def top_week_cmd(ctx: commands.Context, sub: str = None):
    if ctx.invoked_with == "توب" and sub not in (None, "ويك", "week"):
        return

    cursor.execute("SELECT user_id, weekly_xp, streak FROM users ORDER BY weekly_xp DESC LIMIT 10")
    rows = cursor.fetchall()
    if not rows:
        await ctx.send("لا توجد بيانات كافية لتوب الأسبوع حالياً.")
        return

    lines = []
    for idx, (uid, wxp, st) in enumerate(rows, start=1):
        m = ctx.guild.get_member(uid)
        name = m.display_name if m else f"عضو ({uid})"
        lines.append(f"{idx}. **{name}** — نقاط الأسبوع: **{wxp}** | ستريك: **{st}**")

    await ctx.send("**توب الأسبوع (الأكثر تفاعلاً)**\n" + "\n".join(lines))


@bot.command(name="الاغنياء", aliases=["الأغنياء", "هوامير", "rich", "toprich"])
async def rich_cmd(ctx: commands.Context):
    cursor.execute("SELECT user_id, balance FROM users ORDER BY balance DESC LIMIT 10")
    rows = cursor.fetchall()
    if not rows:
        await ctx.send("لا توجد أرصدة مسجلة بعد.")
        return

    lines = []
    for idx, (uid, bal) in enumerate(rows, start=1):
        m = ctx.guild.get_member(uid)
        name = m.display_name if m else f"عضو ({uid})"
        lines.append(f"{idx}. **{name}** — الرصيد: **{bal}**")

    await ctx.send("**قائمة الأغنياء**\n" + "\n".join(lines))


token = os.getenv("DISCORD_TOKEN")
if not token:
    raise RuntimeError("لم يتم العثور على DISCORD_TOKEN.")

bot.run(token)
