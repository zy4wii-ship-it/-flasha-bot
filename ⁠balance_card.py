import sqlite3

def init_card_theme_column(db_path: str = "server_bot.db") -> None:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(users)")
    columns = [row[1] for row in cursor.fetchall()]
    if "card_theme" not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN card_theme TEXT DEFAULT 'dark'")
    conn.commit()
    conn.close()

def set_user_card_theme(user_id: int, theme: str, db_path: str = "server_bot.db") -> None:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO users (user_id, card_theme)
        VALUES (?, ?)
        ON CONFLICT(user_id) DO UPDATE SET card_theme = excluded.card_theme
        """,
        (user_id, theme),
    )
    conn.commit()
    conn.close()

def get_user_card_theme(user_id: int, db_path: str = "server_bot.db") -> str:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT card_theme FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row and row[0] else "dark"
import io
from typing import Dict, Tuple
from PIL import Image, ImageDraw, ImageFont

THEMES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "dark": {
        "bg": (28, 28, 32),
        "panel": (42, 42, 48),
        "accent": (140, 145, 160),
        "badge_streak": (120, 72, 38),
        "badge_rank": (55, 58, 66),
        "text": (245, 245, 248),
        "muted": (175, 178, 188),
    },
    "blue": {
        "bg": (22, 34, 42),
        "panel": (32, 48, 58),
        "accent": (52, 168, 224),
        "badge_streak": (132, 76, 36),
        "badge_rank": (38, 86, 112),
        "text": (242, 248, 252),
        "muted": (165, 190, 205),
    },
    "rose": {
        "bg": (38, 28, 35),
        "panel": (54, 40, 49),
        "accent": (224, 152, 178),
        "badge_streak": (132, 76, 36),
        "badge_rank": (88, 62, 78),
        "text": (250, 244, 247),
        "muted": (195, 172, 184),
    },
    "brown": {
        "bg": (36, 29, 28),
        "panel": (52, 43, 41),
        "accent": (120, 115, 112),
        "badge_streak": (132, 76, 36),
        "badge_rank": (64, 56, 54),
        "text": (248, 245, 244),
        "muted": (185, 176, 174),
    },
}

def _load_font(font_path: str | None, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if font_path:
        try:
            return ImageFont.truetype(font_path, size=size)
        except OSError:
            pass
    return ImageFont.load_default()

def _make_circle_avatar(avatar_bytes: bytes, size: int, border_color: Tuple[int, int, int], border_width: int = 5) -> Image.Image:
    total = size + border_width * 2
    av = Image.open(io.BytesIO(avatar_bytes)).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size, size), fill=255)
    av.putalpha(mask)

    canvas = Image.new("RGBA", (total, total), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.ellipse((0, 0, total - 1, total - 1), fill=border_color)
    canvas.paste(av, (border_width, border_width), av)
    return canvas

def render_balance_card(
    username: str,
    balance: int,
    rank: int,
    streak_days: int,
    avatar_bytes: bytes,
    theme_name: str = "dark",
    font_path: str | None = None,
) -> io.BytesIO:
    palette = THEMES.get(theme_name, THEMES["dark"])
    width, height = 1000, 400

    # قناع الزوايا الدائرية للبطاقة
    card_mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(card_mask).rounded_rectangle((0, 0, width, height), radius=36, fill=255)

    img = Image.new("RGBA", (width, height), palette["bg"])
    draw = ImageDraw.Draw(img)

    font_brand = _load_font(font_path, 22)
    font_name = _load_font(font_path, 42)
    font_badge = _load_font(font_path, 22)
    font_label = _load_font(font_path, 22)
    font_amount = _load_font(font_path, 54)
    font_currency = _load_font(font_path, 28)

    # شعار FLASHA في الأعلى يسارًا
    draw.text((48, 36), "FLASHA", fill=palette["muted"], font=font_brand)

    # الأفاتار الدائري في الأعلى يمينًا
    avatar_img = _make_circle_avatar(avatar_bytes, size=144, border_color=palette["accent"], border_width=5)
    img.paste(avatar_img, (width - 48 - avatar_img.width, 32), avatar_img)

    # اسم العضو
    name_bbox = draw.textbbox((0, 0), username, font=font_name)
    name_w = name_bbox[2] - name_bbox[0]
    name_x = width - 220 - name_w
    draw.text((name_x, 44), username, fill=palette["text"], font=font_name)

    # شارة الترتيب والستريك أسفل الاسم
    streak_label = "يوم واحد" if streak_days == 1 else f"{streak_days} أيام"
    rank_label = f"#{rank}"

    streak_bbox = draw.textbbox((0, 0), streak_label, font=font_badge)
    streak_w = streak_bbox[2] - streak_bbox[0] + 34
    streak_h = 44
    streak_x = width - 220 - streak_w
    streak_y = 106

    draw.rounded_rectangle(
        (streak_x, streak_y, streak_x + streak_w, streak_y + streak_h),
        radius=22,
        fill=palette["badge_streak"],
        outline=palette["accent"],
        width=1,
    )
    draw.text(
        (streak_x + (streak_w - (streak_bbox[2] - streak_bbox[0])) // 2, streak_y + 8),
        streak_label,
        fill=palette["text"],
        font=font_badge,
    )

    rank_bbox = draw.textbbox((0, 0), rank_label, font=font_badge)
    rank_w = rank_bbox[2] - rank_bbox[0] + 34
    rank_h = 44
    rank_x = streak_x - 12 - rank_w
    rank_y = 106

    draw.rounded_rectangle(
        (rank_x, rank_y, rank_x + rank_w, rank_y + rank_h),
        radius=22,
        fill=palette["badge_rank"],
        outline=palette["accent"],
        width=1,
    )
    draw.text(
        (rank_x + (rank_w - (rank_bbox[2] - rank_bbox[0])) // 2, rank_y + 8),
        rank_label,
        fill=palette["text"],
        font=font_badge,
    )

    # الشريط السفلي للرصيد
    panel_rect = (48, 214, width - 48, height - 36)
    draw.rounded_rectangle(
        panel_rect,
        radius=28,
        fill=palette["panel"],
        outline=palette["accent"],
        width=1,
    )

    # دائرة العملات في أقصى يمين الشريط السفلي
    coin_circle_center = (width - 118, 290)
    coin_r = 44
    draw.ellipse(
        (
            coin_circle_center[0] - coin_r,
            coin_circle_center[1] - coin_r,
            coin_circle_center[0] + coin_r,
            coin_circle_center[1] + coin_r,
        ),
        fill=palette["accent"],
    )
    for dy in (-10, 2, 14):
        draw.ellipse(
            (
                coin_circle_center[0] - 20,
                coin_circle_center[1] + dy - 5,
                coin_circle_center[0] + 20,
                coin_circle_center[1] + dy + 7,
            ),
            fill=palette["panel"],
        )

    # كلمة "الرصيد" والرقم + "ريالات"
    label_text = "الرصيد"
    label_bbox = draw.textbbox((0, 0), label_text, font=font_label)
    draw.text(
        (width - 185 - (label_bbox[2] - label_bbox[0]), 234),
        label_text,
        fill=palette["muted"],
        font=font_label,
    )

    amount_str = f"{balance:,}"
    currency_str = "ريالات"
    amount_bbox = draw.textbbox((0, 0), amount_str, font=font_amount)
    curr_bbox = draw.textbbox((0, 0), currency_str, font=font_currency)

    curr_w = curr_bbox[2] - curr_bbox[0]
    amt_w = amount_bbox[2] - amount_bbox[0]

    curr_x = width - 185 - curr_w
    curr_y = 294
    amt_x = curr_x - 14 - amt_w
    amt_y = 266

    draw.text((curr_x, curr_y), currency_str, fill=palette["text"], font=font_currency)
    draw.text((amt_x, amt_y), amount_str, fill=palette["text"], font=font_amount)

    # تطبيق قص الزوايا الدائرية وحفظ الصورة في الذاكرة
    output = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    output.paste(img, (0, 0), card_mask)

    buf = io.BytesIO()
    output.save(buf, format="PNG")
    buf.seek(0)
    return buf
import discord
from discord.ext import commands

class ThemeSelectView(discord.ui.View):
    def __init__(self, target_user_id: int):
        super().__init__(timeout=120)
        self.target_user_id = target_user_id

    async def _update_theme(self, interaction: discord.Interaction, theme_key: str, label_ar: str):
        if interaction.user.id != self.target_user_id:
            await interaction.response.send_message("هذا التخصيص خاص بصاحب البطاقة فقط.", ephemeral=True)
            return
        set_user_card_theme(interaction.user.id, theme_key)
        await interaction.response.send_message(f"تم تحديث ثيم بطاقتك إلى: **{label_ar}**.", ephemeral=True)

    @discord.ui.button(label="داكن", style=discord.ButtonStyle.secondary)
    async def dark_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._update_theme(interaction, "dark", "داكن")

    @discord.ui.button(label="أزرق", style=discord.ButtonStyle.secondary)
    async def blue_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._update_theme(interaction, "blue", "أزرق")

    @discord.ui.button(label="وردي", style=discord.ButtonStyle.secondary)
    async def rose_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._update_theme(interaction, "rose", "وردي")

    @discord.ui.button(label="بني", style=discord.ButtonStyle.secondary)
    async def brown_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._update_theme(interaction, "brown", "بني")

async def send_balance_card(ctx_or_inter, member: discord.Member, balance: int, rank: int, streak_days: int, font_path: str | None = None):
    avatar_bytes = await member.display_avatar.read()
    theme = get_user_card_theme(member.id)
    img_buf = render_balance_card(
        username=member.display_name,
        balance=balance,
        rank=rank,
        streak_days=streak_days,
        avatar_bytes=avatar_bytes,
        theme_name=theme,
        font_path=font_path,
    )
    file = discord.File(fp=img_buf, filename="balance_card.png")
    view = ThemeSelectView(target_user_id=member.id)

    if isinstance(ctx_or_inter, discord.Interaction):
        await ctx_or_inter.response.send_message(file=file, view=view)
    else:
        await ctx_or_inter.send(file=file, view=view)
