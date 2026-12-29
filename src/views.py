from datetime import datetime, timezone

import discord

from src.discord_utils import find_role_by_key, log_event
from src.server_blueprint import REACTION_ROLE_EMOJI_MAP, ROLE_PANEL_EMBED


async def toggle_role(interaction: discord.Interaction, role_key: str):
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        await interaction.response.send_message("Сервер дотор ашиглана уу.", ephemeral=True)
        return
    role = find_role_by_key(interaction.guild, role_key)
    if not role:
        await interaction.response.send_message(
            "Role олдсонгүй. Админаар `/setup-server` ажиллуулна уу.", ephemeral=True
        )
        return

    member = interaction.user
    try:
        if role in member.roles:
            await member.remove_roles(role, reason="Self-service role toggle")
            await interaction.response.send_message(f"➖ **{role.name}** role хасагдлаа.", ephemeral=True)
        else:
            await member.add_roles(role, reason="Self-service role toggle")
            await interaction.response.send_message(f"➕ **{role.name}** role олгогдлоо.", ephemeral=True)
    except discord.Forbidden:
        await interaction.response.send_message(
            "⚠️ Ботын эрх хүрэхгүй байна (ботын Role-ийг Role жагсаалтын дээд талд байрлуулна уу).",
            ephemeral=True,
        )


class RoleSelectView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Дүрэм зөвшөөрөх", emoji="✅", style=discord.ButtonStyle.success, custom_id="htd:role:verified")
    async def btn_verified(self, interaction: discord.Interaction, button: discord.ui.Button):
        await toggle_role(interaction, "verified")

    @discord.ui.button(label="Дижитал & AI", emoji="💻", style=discord.ButtonStyle.primary, custom_id="htd:role:track_ai")
    async def btn_ai(self, interaction: discord.Interaction, button: discord.ui.Button):
        await toggle_role(interaction, "track_ai")

    @discord.ui.button(label="Инженерчлэл", emoji="⚙️", style=discord.ButtonStyle.primary, custom_id="htd:role:track_eng")
    async def btn_eng(self, interaction: discord.Interaction, button: discord.ui.Button):
        await toggle_role(interaction, "track_eng")

    @discord.ui.button(label="Нээлттэй инновац", emoji="💡", style=discord.ButtonStyle.primary, custom_id="htd:role:track_open")
    async def btn_open(self, interaction: discord.Interaction, button: discord.ui.Button):
        await toggle_role(interaction, "track_open")

    @discord.ui.button(label="Зочин / Дэмжигч", emoji="👀", style=discord.ButtonStyle.secondary, custom_id="htd:role:guest")
    async def btn_guest(self, interaction: discord.Interaction, button: discord.ui.Button):
        await toggle_role(interaction, "guest")


class TicketCloseView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Хүсэлт хаах (Close)", emoji="🔒", style=discord.ButtonStyle.danger, custom_id="htd:ticket:close")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        if isinstance(interaction.channel, discord.Thread):
            await interaction.response.send_message("🔒 Энэ тусламжийн сувгийг хаалаа.")
            await interaction.channel.edit(archived=True, locked=True)


class TicketOpenView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Тусламж авах (Хувийн суваг)", emoji="🎫", style=discord.ButtonStyle.primary, custom_id="htd:ticket:open")
    async def open_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.guild or not isinstance(interaction.channel, discord.TextChannel):
            await interaction.response.send_message("Зөвхөн текст сувагт ажиллана.", ephemeral=True)
            return

        thread_name = f"ticket-{interaction.user.name[:20]}"
        thread = await interaction.channel.create_thread(
            name=thread_name,
            type=discord.ChannelType.private_thread,
            invitable=False,
            reason=f"Support ticket by {interaction.user}",
        )
        await thread.add_user(interaction.user)

        org_role = find_role_by_key(interaction.guild, "organizer")
        safe_role = find_role_by_key(interaction.guild, "safeguarding")
        mentions = " ".join(r.mention for r in (org_role, safe_role) if r)

        embed = discord.Embed(
            title="🎫 Хувийн тусламжийн суваг нээгдлээ",
            description=(
                f"Сайн байна уу, {interaction.user.mention}! Асуух зүйл эсвэл хүсэлтээ энд бичнэ үү.\n"
                "*(Зохион байгуулагчид болон хамгааллын хариуцагч удахгүй хариу өгнө.)*"
            ),
            color=discord.Color.from_rgb(249, 115, 22),
        )
        await thread.send(content=mentions, embed=embed, view=TicketCloseView())
        await interaction.response.send_message(f"✅ Таны хувийн суваг нээгдлээ: {thread.mention}", ephemeral=True)
        await log_event(
            interaction.guild,
            "🎫 Шинэ Ticket нээгдлээ",
            f"Хэрэглэгч: {interaction.user.mention} → {thread.mention}",
            discord.Color.orange(),
        )


def build_welcome_embed(member: discord.Member) -> discord.Embed:
    guild = member.guild
    rules_ch = discord.utils.get(guild.text_channels, name="🛡️・rules-and-safety")
    role_ch = discord.utils.get(guild.text_channels, name="🎭・choose-roles")
    ai_ch = discord.utils.get(guild.text_channels, name="🤖・ai-support")

    embed = discord.Embed(
        title=f"🔥 Тавтай морил, {member.display_name}!",
        description=(
            f"{member.mention} **Дарханы Хакатон 2027 (HACK THE DARKHAN)** "
            "албан ёсны Discord серверт нэгдлээ!\n\n"
            f"▸ Дүрэмтэй танилцах: {rules_ch.mention if rules_ch else '`#🛡️・rules-and-safety`'}\n"
            f"▸ Дүрэм зөвшөөрөх & Role авах: {role_ch.mention if role_ch else '`#🎭・choose-roles`'}\n"
            f"▸ Асуулт асуух: {ai_ch.mention if ai_ch else '`#🤖・ai-support`'}"
        ),
        color=discord.Color.from_rgb(249, 115, 22),
        timestamp=datetime.now(timezone.utc),
    )
    if member.display_avatar:
        embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text=f"Гишүүн #{guild.member_count} • ZEVQORA × Хүүхдийн зөвлөл")
    return embed


async def post_reaction_role_panel(channel: discord.TextChannel) -> discord.Message:
    msg = await channel.send(embed=ROLE_PANEL_EMBED, view=RoleSelectView())
    for emoji in REACTION_ROLE_EMOJI_MAP:
        try:
            await msg.add_reaction(emoji)
        except discord.HTTPException:
            pass
    return msg
