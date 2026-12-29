from datetime import datetime, timezone

import discord

from src.server_blueprint import ROLE_SPECS


def find_role_by_key(guild: discord.Guild, key: str) -> discord.Role | None:
    target_name = next((s["name"] for s in ROLE_SPECS if s["key"] == key), None)
    if not target_name:
        return None
    return discord.utils.get(guild.roles, name=target_name)


async def log_event(guild: discord.Guild, title: str, description: str, color: discord.Color):
    log_ch = discord.utils.get(guild.text_channels, name="🔒・bot-logs")
    if not log_ch:
        return
    embed = discord.Embed(
        title=title,
        description=description,
        color=color,
        timestamp=datetime.now(timezone.utc),
    )
    try:
        await log_ch.send(embed=embed)
    except discord.HTTPException:
        pass
