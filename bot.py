import asyncio
import sqlite3
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands

from src.chat import BUSY_MESSAGE, active_users, respond_to_question, server_memory
from src.config import AI_SUPPORT_CHANNEL, BOT_DISPLAY_NAME, DISCORD_TOKEN
from src.conversations import clear_history, purge_expired
from src.discord_utils import find_role_by_key, log_event
from src.privacy import contains_pii
from src.server_blueprint import REACTION_ROLE_EMOJI_MAP, TICKET_PANEL_EMBED, provision_server
from src.server_memory import LEARN_EVERY, recent_chat
from src.views import RoleSelectView, TicketCloseView, TicketOpenView, build_welcome_embed, post_reaction_role_panel

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_member_join(member: discord.Member):
    if member.bot:
        return
    welcome_ch = (
        discord.utils.get(member.guild.text_channels, name="💬・general")
        or discord.utils.get(member.guild.text_channels, name="📌・welcome")
    )
    if welcome_ch:
        try:
            await welcome_ch.send(embed=build_welcome_embed(member))
        except discord.HTTPException:
            pass
    await log_event(
        member.guild,
        "👋 Шинэ гишүүн нэгдлээ",
        f"{member.mention} (`{member.id}`) | Нийт: **{member.guild.member_count}**",
        discord.Color.green(),
    )


@bot.event
async def on_ready():
    bot.add_view(RoleSelectView())
    await asyncio.to_thread(purge_expired)
    for guild in bot.guilds:
        if guild.me and guild.me.nick != BOT_DISPLAY_NAME:
            try:
                await guild.me.edit(nick=BOT_DISPLAY_NAME, reason="Set AI assistant nickname")
            except discord.Forbidden:
                print(f"[READY] Cannot set {BOT_DISPLAY_NAME} nickname in {guild.name}; set it in Server Profile.")
            except discord.HTTPException as exc:
                print(f"[READY] Nickname update failed in {guild.name}: {type(exc).__name__}")
    bot.add_view(TicketOpenView())
    bot.add_view(TicketCloseView())
    server_memory.start(bot.guilds)
    try:
        synced = await bot.tree.sync()
        print(f"[READY] {bot.user} logged in | Synced {len(synced)} slash command(s)")
    except Exception as exc:
        print(f"[READY] {bot.user} logged in | Slash sync failed: {exc}")


@bot.tree.command(
    name="setup-server",
    description="Дарханы Хакатон 2027 Discord серверийн role, permission, суваг, panel-уудыг үүсгэнэ (Admin)",
)
@app_commands.checks.has_permissions(administrator=True)
async def setup_server_slash(interaction: discord.Interaction):
    if not interaction.guild:
        await interaction.response.send_message("Энэ командыг зөвхөн сервер дотор ажиллуулна.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True, thinking=True)
    log_lines, meta = await provision_server(interaction.guild)

    # Post Role Selection Panel if newly created or empty
    role_ch = interaction.guild.get_channel(meta["role_channel_id"])
    if isinstance(role_ch, discord.TextChannel):
        has_panel = False
        async for m in role_ch.history(limit=10):
            if m.author == bot.user and m.embeds:
                has_panel = True
                break
        if meta["role_channel_new"] or not has_panel:
            await post_reaction_role_panel(role_ch)

    # Post Ticket Panel if newly created
    ticket_ch = interaction.guild.get_channel(meta["ticket_channel_id"])
    if isinstance(ticket_ch, discord.TextChannel) and meta["ticket_channel_new"]:
        await ticket_ch.send(embed=TICKET_PANEL_EMBED, view=TicketOpenView())

    summary = "\n".join(f"• {item}" for item in log_lines[:25]) if log_lines else "Бүх суваг, role аль хэдийн бэлэн байна."
    if len(log_lines) > 25:
        summary += f"\n... ба бусад {len(log_lines) - 25} зүйл"

    await interaction.followup.send(
        f"✅ **Серверийн бүтэц ба тохиргоо шинэчлэгдлээ:**\n{summary}",
        ephemeral=True,
    )


@bot.tree.command(
    name="reaction-role",
    description="Reaction Role (товч + эможи) самбарыг сувагт дахин нийтлэх (Admin)",
)
@app_commands.describe(channel="Нийтлэх суваг (хоосон орхивол #🎭・choose-roles)")
@app_commands.checks.has_permissions(administrator=True)
async def reaction_role_slash(
    interaction: discord.Interaction,
    channel: discord.TextChannel | None = None,
):
    if not interaction.guild:
        return
    target = channel or discord.utils.get(interaction.guild.text_channels, name="🎭・choose-roles")
    if not target:
        await interaction.response.send_message(
            "`#🎭・choose-roles` суваг олдсонгүй. Эхлээд `/setup-server` ажиллуулна уу.", ephemeral=True
        )
        return
    await interaction.response.defer(ephemeral=True, thinking=True)
    msg = await post_reaction_role_panel(target)
    await interaction.followup.send(f"✅ Reaction Role самбар нийтлэгдлээ: {msg.jump_url}", ephemeral=True)


@bot.tree.command(
    name="welcome-test",
    description="Тавтай морил (Welcome) картыг шалгаж харах (Admin)",
)
@app_commands.checks.has_permissions(administrator=True)
async def welcome_test_slash(interaction: discord.Interaction):
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        return
    await interaction.response.send_message(embed=build_welcome_embed(interaction.user), ephemeral=True)


@bot.tree.command(name="announce", description="Албан ёсны зарлалыг гоёмсог форматаар нийтлэх (Organizer/Admin)")
@app_commands.describe(
    channel="Зарлал нийтлэх суваг (жишээ нь #📢・announcements)",
    title="Зарлалын гарчиг",
    message="Зарлалын үндсэн текст",
    tag="Шошго (жишээ нь: АЛБАН ЁСНЫ ЗАР, БҮРТГЭЛ, АНХААР)",
    ping_role="Дуудах Role (сонголтоор)",
)
@app_commands.checks.has_permissions(manage_messages=True)
async def announce_slash(
    interaction: discord.Interaction,
    channel: discord.TextChannel,
    title: str,
    message: str,
    tag: str = "📢 АЛБАН МЭДЭЭЛЭЛ",
    ping_role: discord.Role | None = None,
):
    if not interaction.guild:
        return
    embed = discord.Embed(
        title=f"🔥 {title}",
        description=message.replace("\\n", "\n"),
        color=discord.Color.from_rgb(249, 115, 22),
        timestamp=datetime.now(timezone.utc),
    )
    embed.set_author(name=tag)
    embed.set_footer(text=f"Нийтэлсэн: {interaction.user.display_name} • Дарханы Хакатон 2027")

    content = ping_role.mention if ping_role else None
    sent = await channel.send(content=content, embed=embed)
    await interaction.response.send_message(f"✅ Зарлал амжилттай нийтлэгдлээ: {sent.jump_url}", ephemeral=True)
    await log_event(
        interaction.guild,
        "📢 Зарлал нийтлэгдлээ",
        f"{interaction.user.mention} → {channel.mention}: **{title}**",
        discord.Color.blue(),
    )


@bot.tree.command(name="ask", description="Tarvaga AI-аас асууж, харилцан ярилцах")
@app_commands.describe(question="Таны асуулт")
async def ask_slash(interaction: discord.Interaction, question: str):
    if contains_pii(question):
        await interaction.response.send_message(
            "🛡️ Анхаар: Утасны дугаар, имэйл зэрэг хувийн мэдээллийг нээлттэй суваг болон AI-д бичихгүй байхыг хүсье.",
            ephemeral=True,
        )
        return

    await interaction.response.defer(thinking=True)

    async def send(text):
        await interaction.followup.send(text, allowed_mentions=discord.AllowedMentions.none())

    recent = await recent_chat(interaction.channel, bot.user) if interaction.channel else ""
    await respond_to_question(
        question, interaction.guild, interaction.channel_id or 0, interaction.user.id, send, recent,
    )


@bot.tree.command(name="memory", description="Бот серверийн чатаас юу сурснаа харуулна, эсвэл арилгана (Admin)")
@app_commands.describe(clear="Сурсан бүхнээ мартуулах")
@app_commands.default_permissions(administrator=True)
@app_commands.checks.has_permissions(administrator=True)
@app_commands.guild_only()
async def memory_slash(interaction: discord.Interaction, clear: bool = False):
    if clear:
        await asyncio.to_thread(server_memory.clear, interaction.guild.id)
        await interaction.response.send_message("✅ Чатаас сурсан бүхнээ мартлаа. Одооноос шинээр сурна.", ephemeral=True)
        return
    notes, updated_at = await asyncio.to_thread(server_memory.load, interaction.guild.id)
    waiting = len(server_memory.pending.get(interaction.guild.id, []))
    embed = discord.Embed(title="🧠 Чатаас сурсан зүйлс", description=notes or "Одоогоор тэмдэглэл алга.", color=discord.Color.teal())
    if updated_at:
        embed.add_field(name="Сүүлд шинэчилсэн", value=discord.utils.format_dt(datetime.fromtimestamp(updated_at, timezone.utc), "R"))
    embed.set_footer(text=f"{waiting}/{LEARN_EVERY} шинэ мессеж хуримтлагдсан. {LEARN_EVERY} болоход тэмдэглэл шинэчлэгдэнэ.")
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="forget", description="Энэ суваг дахь өөрийн AI ярианы түүхийг арилгах")
async def forget_slash(interaction: discord.Interaction):
    if interaction.user.id in active_users:
        await interaction.response.send_message(BUSY_MESSAGE, ephemeral=True)
        return
    active_users.add(interaction.user.id)
    try:
        await interaction.response.defer(ephemeral=True)
        await asyncio.to_thread(
            clear_history,
            interaction.guild.id if interaction.guild else 0,
            interaction.channel_id or 0, interaction.user.id,
        )
        await interaction.followup.send("✅ Энэ суваг дахь таны AI ярианы түүх ариллаа. Discord мессежүүд хэвээр үлдэнэ.", ephemeral=True)
    except sqlite3.Error:
        await interaction.followup.send("⚠️ Түүхийг арилгаж чадсангүй. Дахин оролдоорой.", ephemeral=True)
    finally:
        active_users.discard(interaction.user.id)


@bot.event
async def on_raw_reaction_add(payload: discord.RawReactionActionEvent):
    if payload.member is None or payload.member.bot:
        return
    guild = bot.get_guild(payload.guild_id) if payload.guild_id else None
    if not guild:
        return
    channel = guild.get_channel(payload.channel_id)
    if not isinstance(channel, discord.TextChannel) or channel.name != "🎭・choose-roles":
        return
    role_key = REACTION_ROLE_EMOJI_MAP.get(str(payload.emoji))
    if not role_key:
        return
    role = find_role_by_key(guild, role_key)
    if role:
        try:
            await payload.member.add_roles(role, reason="Reaction role add")
        except discord.HTTPException:
            pass


@bot.event
async def on_raw_reaction_remove(payload: discord.RawReactionActionEvent):
    guild = bot.get_guild(payload.guild_id) if payload.guild_id else None
    if not guild:
        return
    channel = guild.get_channel(payload.channel_id)
    if not isinstance(channel, discord.TextChannel) or channel.name != "🎭・choose-roles":
        return
    member = guild.get_member(payload.user_id)
    if member is None or member.bot:
        return
    role_key = REACTION_ROLE_EMOJI_MAP.get(str(payload.emoji))
    if not role_key:
        return
    role = find_role_by_key(guild, role_key)
    if role:
        try:
            await member.remove_roles(role, reason="Reaction role remove")
        except discord.HTTPException:
            pass


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot or not message.guild:
        return

    # Public PII protection across all non-staff channels
    if not message.channel.name.startswith("🔒") and contains_pii(message.content):
        try:
            await message.delete()
        except discord.HTTPException:
            pass
        await message.channel.send(
            f"🛡️ {message.author.mention} Хүүхэд хамгааллын дүрмээр утасны дугаар, имэйл зэрэг хувийн "
            "мэдээллийг нээлттэй сувагт бичихгүй шүү. Шаардлагатай бол `#🎫・support-ticket` ашиглаарай.",
            delete_after=15,
        )
        await log_event(
            message.guild,
            "🛡️ PII устгагдлаа",
            f"Хэрэглэгч: {message.author.mention} | Суваг: {message.channel.mention} *(агуулгыг хадгалаагүй)*",
            discord.Color.red(),
        )
        return

    server_memory.notice(message)
    await bot.process_commands(message)

    ch_name = message.channel.name.lower()
    is_ai_channel = ch_name in {AI_SUPPORT_CHANNEL, "ai-support", "🤖・ai-support", "ai-туслах", "🤖・ai-туслах"}
    is_mentioned = bot.user is not None and bot.user in message.mentions
    if not (is_ai_channel or is_mentioned):
        return

    content = message.content
    if bot.user:
        content = content.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()
    if not content or contains_pii(content):
        return

    async def send(text):
        await message.reply(text, mention_author=False, allowed_mentions=discord.AllowedMentions.none())

    async with message.channel.typing():
        recent = await recent_chat(message.channel, bot.user, before=message)
        await respond_to_question(
            content, message.guild, message.channel.id, message.author.id, send, recent,
        )


if __name__ == "__main__":
    if not DISCORD_TOKEN:
        raise RuntimeError("DISCORD_TOKEN .env файлд тохируулаагүй байна.")
    bot.run(DISCORD_TOKEN, root_logger=True)
