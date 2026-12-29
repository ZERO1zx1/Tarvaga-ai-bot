import discord

# New name -> previous name: reuse existing channels and preserve message history.
LEGACY_NAMES = {
    "📌・welcome": "📌・тавтай-морил",
    "📢・announcements": "📢・зарлал",
    "🛡️・rules-and-safety": "🛡️・дүрэм-аюулгүй-байдал",
    "📅・schedule-and-judging": "📅・хөтөлбөр-шүүлт",
    "🎭・choose-roles": "🎭・role-сонгох",
    "🤖・ai-support": "🤖・ai-туслах",
    "🎫・support-ticket": "🎫・тусламж-ticket",
    "💬・general": "💬・ерөнхий-чат",
    "🤝・find-a-team": "🤝・баг-хайх",
    "💻・digital-and-ai": "💻・дижитал-ба-ai",
    "⚙️・engineering": "⚙️・инженерчлэл",
    "💡・open-innovation": "💡・нээлттэй-инновац",
    "🔒・organizers": "🔒・зохион-байгуулагч",
    "🔒・mentors-and-judges": "🔒・ментор-шүүгч",
    "🔒・bot-logs": "🔒・ботын-лог",
    "🎙️・𝐋𝐨𝐛𝐛𝐲": "🎙️・Lobby",
    "🔊・𝐓𝐞𝐚𝐦 01": "🔊・Багийн өрөө 1",
    "🔊・𝐓𝐞𝐚𝐦 02": "🔊・Багийн өрөө 2",
    "🧠・𝐌𝐞𝐧𝐭𝐨𝐫 𝐋𝐨𝐮𝐧𝐠𝐞": "🧠・Ментор зөвлөгөө",
    "✦ ━ 📌 𝐈𝐍𝐅𝐎𝐑𝐌𝐀𝐓𝐈𝐎𝐍 ━ ✦": "╭─ 📌 𝐈𝐍𝐅𝐎・МЭДЭЭЛЭЛ",
    "✦ ━ 🎭 𝐑𝐎𝐋𝐄𝐒 ━ ✦": "╭─ 🎭 𝐑𝐎𝐋𝐄𝐒・СОНГОЛТ",
    "✦ ━ 🤖 𝐀𝐈 & 𝐒𝐔𝐏𝐏𝐎𝐑𝐓 ━ ✦": "╭─ 🤖 𝐀𝐈 & 𝐒𝐔𝐏𝐏𝐎𝐑𝐓",
    "✦ ━ 💬 𝐂𝐎𝐌𝐌𝐔𝐍𝐈𝐓𝐘 ━ ✦": "╭─ 💬 𝐂𝐎𝐌𝐌𝐔𝐍𝐈𝐓𝐘・ХАРИЛЦАА",
    "✦ ━ 🚀 𝐈𝐍𝐍𝐎𝐕𝐀𝐓𝐈𝐎𝐍 𝐓𝐑𝐀𝐂𝐊𝐒 ━ ✦": "╭─ 🚀 𝐓𝐑𝐀𝐂𝐊𝐒・ЧИГЛЭЛҮҮД",
    "✦ ━ 🔒 𝐒𝐓𝐀𝐅𝐅 𝐇𝐐 ━ ✦": "╭─ 🔒 𝐒𝐓𝐀𝐅𝐅・УДИРДЛАГА",
    "✦ ━ 🎙️ 𝐕𝐎𝐈𝐂𝐄 𝐋𝐎𝐔𝐍𝐆𝐄 ━ ✦": "╭─ 🎙️ 𝐕𝐎𝐈𝐂𝐄・ДУУТ ӨРӨӨ"
}

# Unicode small-caps / bold-serif role names with symbols & hierarchy
ROLE_SPECS = [
    {"key": "organizer", "name": "👑 𝐎𝐫𝐠𝐚𝐧𝐢𝐳𝐞𝐫", "color": discord.Color.from_rgb(249, 115, 22), "hoist": True},
    {"key": "safeguarding", "name": "🛡️ 𝐒𝐚𝐟𝐞𝐠𝐮𝐚𝐫𝐝𝐢𝐧𝐠", "color": discord.Color.from_rgb(239, 68, 68), "hoist": True},
    {"key": "mentor", "name": "🧠 𝐌𝐞𝐧𝐭𝐨𝐫", "color": discord.Color.from_rgb(59, 130, 246), "hoist": True},
    {"key": "judge", "name": "⚖️ 𝐉𝐮𝐝𝐠𝐞", "color": discord.Color.from_rgb(139, 92, 246), "hoist": True},
    {"key": "participant", "name": "🎟️ 𝐏𝐚𝐫𝐭𝐢𝐜𝐢𝐩𝐚𝐧𝐭", "color": discord.Color.from_rgb(34, 197, 94), "hoist": True},
    {"key": "track_ai", "name": "💻 𝐃𝐢𝐠𝐢𝐭𝐚𝐥 & 𝐀𝐈", "color": discord.Color.from_rgb(6, 182, 212), "hoist": False},
    {"key": "track_eng", "name": "⚙️ 𝐈𝐧𝐯𝐞𝐧𝐭𝐢𝐨𝐧 & 𝐄𝐧𝐠", "color": discord.Color.from_rgb(245, 158, 11), "hoist": False},
    {"key": "track_open", "name": "💡 𝐎𝐩𝐞𝐧 𝐈𝐧𝐧𝐨𝐯𝐚𝐭𝐢𝐨𝐧", "color": discord.Color.from_rgb(16, 185, 129), "hoist": False},
    {"key": "guest", "name": "👀 𝐆𝐮𝐞𝐬𝐭", "color": discord.Color.light_grey(), "hoist": False},
    {"key": "verified", "name": "✅ 𝐑𝐮𝐥𝐞𝐬 𝐀𝐜𝐜𝐞𝐩𝐭𝐞𝐝", "color": discord.Color.teal(), "hoist": False},
]

REACTION_ROLE_EMOJI_MAP = {
    "✅": "verified",
    "💻": "track_ai",
    "⚙️": "track_eng",
    "💡": "track_open",
    "👀": "guest",
}

WELCOME_EMBED = discord.Embed(
    title="🔥 𝐇𝐀𝐂𝐊 𝐓𝐇𝐄 𝐃𝐀𝐑𝐊𝐇𝐀𝐍 𝟐𝟎𝟐𝟕 — Тавтай морил!",
    description=(
        "Дархан-Уул аймгийн ЕБС-ийн сурагчдын технологи, инновацын хакатоны "
        "албан ёсны мэдээлэл, баг бүрдүүлэлт болон дэмжлэгийн Discord сервер.\n\n"
        "╭──────────────────────────────────╮\n"
        "│ 📌 **Төлөв:** Хэлэлцүүлэх / батлуулах төсөл *(бүртгэл нээгдээгүй)*\n"
        "│ 📅 **Төлөвлөсөн өдөр:** 2027.03.13 (Бямба) · 12:30–17:30\n"
        "│ 🏫 **Төлөвлөсөн байр:** Дархан-Уул аймаг, 31 дүгээр сургууль\n"
        "│ 👥 **Багтаамж:** 150 сурагч (1–4 гишүүнтэй баг · Үнэ төлбөргүй)\n"
        "╰──────────────────────────────────╯"
    ),
    color=discord.Color.from_rgb(249, 115, 22),
)
WELCOME_EMBED.add_field(
    name="🧭 𝐒𝐓𝐀𝐑𝐓 𝐇𝐄𝐑𝐄 • Хаанаас эхлэх вэ?",
    value=(
        "▸ `🛡️・rules-and-safety` — Хүүхэд хамгаалал, ёс зүйн дүрэмтэй танилцах\n"
        "▸ `🎭・choose-roles` — Дүрмээ зөвшөөрч, сонирхсон чиглэлээ сонгох\n"
        "▸ `📅・schedule-and-judging` — Өдрийн хуваарь ба 100 онооны шалгуур харах\n"
        "▸ `🤖・ai-support` — Хакатоны талаар асууж шууд хариулт авах"
    ),
    inline=False,
)
WELCOME_EMBED.set_footer(text="ZEVQORA × Дархан-Уул аймгийн Хүүхдийн зөвлөл (Төлөвлөсөн)")

RULES_EMBED = discord.Embed(
    title="🛡️ 𝐒𝐀𝐅𝐄𝐆𝐔𝐀𝐑𝐃𝐈𝐍𝐆 & 𝐑𝐔𝐋𝐄𝐒 • Дүрэм ба Аюулгүй байдал",
    description="Оролцогч, зөвлөх, шүүгч, ажилтан, зочин бүр дараах дүрмийг чанд мөрдөнэ.",
    color=discord.Color.from_rgb(239, 68, 68),
)
RULES_EMBED.add_field(
    name="1️⃣ Хувийн мэдээлэл БИЧИХГҮЙ (Хүүхэд хамгаалал)",
    value=(
        "Нээлттэй чат болон `#🤖・ai-support` сувагт **утасны дугаар, гэрийн хаяг, "
        "регистр, эрүүл мэнд/харшлын мэдээлэл, эцэг эхийн утас** бичихийг хатуу хориглоно."
    ),
    inline=False,
)
RULES_EMBED.add_field(
    name="2️⃣ Тамхи, вэйп, согтууруулах ундааны 100% хориг",
    value=(
        "Сургуулийн байр, гаднах талбайд тамхи, цахилгаан тамхи (вэйп), ууршуулагч, "
        "согтууруулах ундаа авчрах, хэрэглэх, дамжуулах, сурталчлахыг бүх хүнд хориглоно."
    ),
    inline=False,
)
RULES_EMBED.add_field(
    name="3️⃣ Харилцаа, шударга оролцоо ба Оюуны өмч",
    value=(
        "Дарамт, ялгаварлал, зөвшөөрөлгүй зураг/бичлэг авахыг хориглоно. "
        "Бүтээлийн өмчлөх эрх сурагч/багт үлдэнэ; өмнөх материал болон AI хэрэглээг мэдүүлнэ."
    ),
    inline=False,
)
RULES_EMBED.add_field(
    name="🚨 Яаралтай тусламжийн дугаарууд",
    value="Гал: `101` · Цагдаа: `102` · Эмнэлэг: `103` · Хүүхдийн тусламж: `108`",
    inline=False,
)

SCHEDULE_EMBED = discord.Embed(
    title="📅 𝐒𝐂𝐇𝐄𝐃𝐔𝐋𝐄 & 𝐉𝐔𝐃𝐆𝐈𝐍𝐆 • Хөтөлбөр ба Шүүлт",
    description="Нийт 5 цагийн хөтөлбөр *(12:30–17:30, хонохгүй)*. Албан ёсны баталгаажуулалтын дараа зарлана.",
    color=discord.Color.from_rgb(59, 130, 246),
)
SCHEDULE_EMBED.add_field(
    name="🕒 Өдрийн хуваарь (Төлөвлөсөн)",
    value=(
        "`12:30–12:50` ▸ Бүртгэл, нээлт, аюулгүй ажиллагааны заавар\n"
        "`12:50–14:35` ▸ Бүтээл хөгжүүлэх (зөвлөхтэй ажиллах)\n"
        "`14:35–14:45` ▸ Бүтээл илгээх, үзэсгэлэнд бэлтгэх\n"
        "`14:45–16:15` ▸ Бүх багийн үзэсгэлэн, шүүлт (3+ үнэлгээ)\n"
        "`16:15–16:25` ▸ Үнэлгээ нэгтгэх\n"
        "`16:25–17:20` ▸ Эцсийн шат (6 хүртэл баг: 5 мин + 3 мин)\n"
        "`17:20–17:30` ▸ Хаалт, асран хамгаалагчид хүлээлгэн өгөх"
    ),
    inline=False,
)
SCHEDULE_EMBED.add_field(
    name="⚖️ 100 Онооны шалгуур",
    value=(
        "▸ Асуудал ба хэрэгцээ: **20** оноо\n"
        "▸ Ажиллагаа ба туршилт: **25** оноо\n"
        "▸ Шинэлэг байдал: **15** оноо\n"
        "▸ Сурагчийн ойлголт ба хувь нэмэр: **25** оноо\n"
        "▸ Хөгжих боломж ба танилцуулга: **15** оноо"
    ),
    inline=False,
)

ROLE_PANEL_EMBED = discord.Embed(
    title="🎭 𝐑𝐎𝐋𝐄 𝐒𝐄𝐋𝐄𝐂𝐓𝐈𝐎𝐍 • Дүрэм зөвшөөрөх & Чиглэл сонгох",
    description=(
        "Доорх товч эсвэл эможи дээр дарж өөрийн дүр (Role)-ээ авна уу.\n\n"
        "✅ **Дүрэм зөвшөөрөх** — Аюулгүй байдлын дүрмийг зөвшөөрч суваг нээх\n"
        "💻 **Дижитал & AI** — Программ, веб, AI чиглэл\n"
        "⚙️ **Инженерчлэл** — Робот, төхөөрөмж, биет прототип\n"
        "💡 **Нээлттэй инновац** — Нийгэм, боловсрол, байгаль орчны шийдэл\n"
        "👀 **Зочин / Дэмжигч** — Мэдээлэл авах сонирхогч"
    ),
    color=discord.Color.from_rgb(16, 185, 129),
)
ROLE_PANEL_EMBED.set_footer(text="Товч дээр дахин дарвал тухайн Role-ийг хасна (toggle).")

TICKET_PANEL_EMBED = discord.Embed(
    title="🎫 𝐒𝐔𝐏𝐏𝐎𝐑𝐓 𝐓𝐈𝐂𝐊𝐄𝐓 • Зохион байгуулагчтай холбогдох",
    description=(
        "Хэрэв танд хакатоны зохион байгуулалт, багийн асуудал, гомдол эсвэл "
        "**хувийн мэдээлэлтэй холбоотой** асуулт байвал доорх товчийг дарна уу.\n\n"
        "🔒 **Зөвхөн та болон зохион байгуулагчид** харах нууц утас (Private Thread) нээгдэнэ."
    ),
    color=discord.Color.from_rgb(249, 115, 22),
)


async def provision_server(guild: discord.Guild) -> tuple[list[str], dict[str, int]]:
    """
    Idempotently creates/updates roles, categories, granular permissions,
    channels, and starter embeds. Returns (log_lines, role_id_map).
    """
    log: list[str] = []

    # 1. Roles
    existing_roles = {r.name: r for r in guild.roles}
    roles_by_key: dict[str, discord.Role] = {}
    for spec in ROLE_SPECS:
        role = existing_roles.get(spec["name"])
        if role is None:
            role = await guild.create_role(
                name=spec["name"],
                color=spec["color"],
                hoist=spec["hoist"],
                mentionable=True,
                reason="Hack The Darkhan 2027 professional setup",
            )
            log.append(f"Role үүслээ: {spec['name']}")
        roles_by_key[spec["key"]] = role

    everyone = guild.default_role
    org = roles_by_key["organizer"]
    safe = roles_by_key["safeguarding"]
    mentor = roles_by_key["mentor"]
    judge = roles_by_key["judge"]
    bot_member = guild.me

    # Granular Permission Overwrites
    info_overwrites = {
        everyone: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=False,
            add_reactions=True,
            create_public_threads=False,
            create_private_threads=False,
        ),
        org: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True),
        bot_member: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True),
    }

    role_panel_overwrites = {
        everyone: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=False,
            add_reactions=True,
            read_message_history=True,
        ),
        org: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        bot_member: discord.PermissionOverwrite(view_channel=True, send_messages=True, add_reactions=True),
    }

    ticket_overwrites = {
        everyone: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=False,
            send_messages_in_threads=True,
            create_private_threads=False,
            create_public_threads=False,
        ),
        org: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_threads=True),
        safe: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_threads=True),
        bot_member: discord.PermissionOverwrite(
            view_channel=True, send_messages=True, create_private_threads=True, manage_threads=True
        ),
    }

    staff_overwrites = {
        everyone: discord.PermissionOverwrite(view_channel=False),
        org: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        safe: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        bot_member: discord.PermissionOverwrite(view_channel=True, send_messages=True),
    }

    mentor_judge_overwrites = {
        everyone: discord.PermissionOverwrite(view_channel=False),
        org: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        safe: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        mentor: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        judge: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        bot_member: discord.PermissionOverwrite(view_channel=True, send_messages=True),
    }

    async def get_or_create_category(name: str, overwrites: dict | None = None) -> discord.CategoryChannel:
        cat = discord.utils.get(guild.categories, name=name)
        if cat is None and name in LEGACY_NAMES:
            cat = discord.utils.get(guild.categories, name=LEGACY_NAMES[name])
            if cat is not None:
                cat = await cat.edit(name=name, reason="HTD 2027 English channel names")
                log.append(f"Нэр шинэчлэгдлээ: {name}")
        if cat is None:
            cat = await guild.create_category(
                name, overwrites=overwrites or {}, reason="HTD 2027 setup"
            )
            log.append(f"Category үүслээ: {name}")
        elif overwrites:
            await cat.edit(overwrites=overwrites)
        return cat

    async def get_or_create_text(
        category: discord.CategoryChannel,
        name: str,
        topic: str = "",
        overwrites: dict | None = None,
        slowmode: int = 0,
        embed: discord.Embed | None = None,
    ) -> tuple[discord.TextChannel, bool]:
        ch = discord.utils.get(guild.text_channels, name=name)
        if ch is None and name in LEGACY_NAMES:
            ch = discord.utils.get(guild.text_channels, name=LEGACY_NAMES[name])
            if ch is not None:
                ch = await ch.edit(name=name, reason="HTD 2027 English channel names")
                log.append(f"Нэр шинэчлэгдлээ: {name}")
        created_new = False
        if ch is None:
            ch = await guild.create_text_channel(
                name=name,
                category=category,
                topic=topic,
                overwrites=overwrites or {},
                slowmode_delay=slowmode,
                reason="HTD 2027 setup",
            )
            created_new = True
            log.append(f"Channel үүслээ: #{name}")
        else:
            await ch.edit(category=category, topic=topic, slowmode_delay=slowmode)
            if overwrites is not None:
                await ch.edit(overwrites=overwrites)
        if created_new and embed is not None:
            msg = await ch.send(embed=embed)
            try:
                await msg.pin()
            except discord.HTTPException:
                pass
        return ch, created_new

    async def get_or_create_voice(category: discord.CategoryChannel, name: str) -> discord.VoiceChannel:
        vc = discord.utils.get(guild.voice_channels, name=name)
        if vc is None and name in LEGACY_NAMES:
            vc = discord.utils.get(guild.voice_channels, name=LEGACY_NAMES[name])
            if vc is not None:
                vc = await vc.edit(name=name, reason="HTD 2027 English channel names")
                log.append(f"Нэр шинэчлэгдлээ: {name}")
        if vc is None:
            vc = await guild.create_voice_channel(name=name, category=category, reason="HTD 2027 setup")
            log.append(f"Voice үүслээ: {name}")
        return vc

    # 2. Categories & Channels
    info_cat = await get_or_create_category("✦ ━ 📌 𝐈𝐍𝐅𝐎𝐑𝐌𝐀𝐓𝐈𝐎𝐍 ━ ✦", info_overwrites)
    await get_or_create_text(info_cat, "📌・welcome", "Дарханы Хакатон 2027 танилцуулга", info_overwrites, embed=WELCOME_EMBED)
    await get_or_create_text(info_cat, "📢・announcements", "Албан ёсны зарлал, бүртгэлийн мэдээлэл", info_overwrites)
    await get_or_create_text(info_cat, "🛡️・rules-and-safety", "Хүүхэд хамгаалал, ёс зүйн дүрэм", info_overwrites, embed=RULES_EMBED)
    await get_or_create_text(info_cat, "📅・schedule-and-judging", "Өдрийн хөтөлбөр ба 100 онооны шалгуур", info_overwrites, embed=SCHEDULE_EMBED)

    roles_cat = await get_or_create_category("✦ ━ 🎭 𝐑𝐎𝐋𝐄𝐒 ━ ✦", role_panel_overwrites)
    role_ch, role_ch_new = await get_or_create_text(
        roles_cat,
        "🎭・choose-roles",
        "Дүрэм зөвшөөрөх болон чиглэлээ сонгох суваг",
        role_panel_overwrites,
    )

    support_cat = await get_or_create_category("✦ ━ 🤖 𝐀𝐈 & 𝐒𝐔𝐏𝐏𝐎𝐑𝐓 ━ ✦")
    await get_or_create_text(
        support_cat,
        "🤖・ai-support",
        "Хакатоны дүрэм, хөтөлбөр, оролцооны талаар асуугаарай (хувийн мэдээлэл бичихгүй!)",
        slowmode=5,
    )
    ticket_ch, ticket_ch_new = await get_or_create_text(
        support_cat,
        "🎫・support-ticket",
        "Зохион байгуулагчдаас хувийн сувгаар тусламж авах",
        ticket_overwrites,
    )

    comm_cat = await get_or_create_category("✦ ━ 💬 𝐂𝐎𝐌𝐌𝐔𝐍𝐈𝐓𝐘 ━ ✦")
    await get_or_create_text(comm_cat, "💬・general", "Чөлөөт яриа, танилцах", slowmode=3)
    await get_or_create_text(
        comm_cat,
        "🤝・find-a-team",
        "1–4 хүнтэй баг бүрдүүлэх (чадвар, чиглэлээ бичээрэй; утас/хаяг бичихгүй)",
        slowmode=10,
    )

    tracks_cat = await get_or_create_category("✦ ━ 🚀 𝐈𝐍𝐍𝐎𝐕𝐀𝐓𝐈𝐎𝐍 𝐓𝐑𝐀𝐂𝐊𝐒 ━ ✦")
    await get_or_create_text(tracks_cat, "💻・digital-and-ai", "Дижитал технологи, хиймэл оюун ухаан", slowmode=3)
    await get_or_create_text(tracks_cat, "⚙️・engineering", "Шинэ бүтээл, инженерчлэл", slowmode=3)
    await get_or_create_text(tracks_cat, "💡・open-innovation", "Нээлттэй инновац", slowmode=3)

    staff_cat = await get_or_create_category("✦ ━ 🔒 𝐒𝐓𝐀𝐅𝐅 𝐇𝐐 ━ ✦", staff_overwrites)
    await get_or_create_text(staff_cat, "🔒・organizers", "Дотоод зохион байгуулалт", staff_overwrites)
    await get_or_create_text(staff_cat, "🔒・mentors-and-judges", "Ментор ба шүүгчдийн дотоод суваг", mentor_judge_overwrites)
    await get_or_create_text(staff_cat, "🔒・bot-logs", "PII сэрэмжлүүлэг, зарлал, ticket бүртгэл", staff_overwrites)

    voice_cat = await get_or_create_category("✦ ━ 🎙️ 𝐕𝐎𝐈𝐂𝐄 𝐋𝐎𝐔𝐍𝐆𝐄 ━ ✦")
    await get_or_create_voice(voice_cat, "🎙️・𝐋𝐨𝐛𝐛𝐲")
    await get_or_create_voice(voice_cat, "🔊・𝐓𝐞𝐚𝐦 01")
    await get_or_create_voice(voice_cat, "🔊・𝐓𝐞𝐚𝐦 02")
    await get_or_create_voice(voice_cat, "🧠・𝐌𝐞𝐧𝐭𝐨𝐫 𝐋𝐨𝐮𝐧𝐠𝐞")

    role_ids = {k: r.id for k, r in roles_by_key.items()}
    return log, {
        "role_channel_id": role_ch.id,
        "role_channel_new": int(role_ch_new),
        "ticket_channel_id": ticket_ch.id,
        "ticket_channel_new": int(ticket_ch_new),
        "roles": role_ids,
    }
