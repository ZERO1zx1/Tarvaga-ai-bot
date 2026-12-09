# Tarvaga AI — Hack The Darkhan 2027 Discord Bot

Дарханы Хакатон 2027 арга хэмжээнд зориулсан мэргэжлийн түвшний Discord сервер тохируулагч болон AI туслах бот.

## Онцлогууд
- **Мэргэжлийн серверийн бүтэц (`/setup-server`):** Unicode small-caps / serif фонт, симбол бүхий category, суваг, role-ууд болон нарийвчилсан `PermissionOverwrite` (Read-only мэдээлэл, Staff-only нууц бүс, Private Ticket суваг).
- **Reaction Role & Button Panel (`#🎭・choose-roles`):** Товч дарах болон эможи (`✅`, `💻`, `⚙️`, `💡`, `👀`) дарах аль ч аргаар Role авах/хасах (бот унтарч ассан ч хэвийн ажиллана).
- **Хувийн тусламжийн Ticket (`#🎫・support-ticket`):** Зөвхөн тухайн оролцогч + `Organizer` + `Safeguarding` харах Private Thread үүсгэнэ.
- **Албан ёсны зарлалын систем (`/announce`):** Гарчиг, шошго, Role ping-тэй гоёмсог embed зарлал нийтэлж, `#🔒・bot-logs` руу бүртгэнэ.
- **Найрсаг ерөнхий AI туслах & Хүүхэд хамгаалал (`#🤖・ai-support`, `/ask`):** Ерөнхий асуултад AI-ийн мэдлэгээр хариулж, хакатоны асуултад `knowledge_base.md` болон албан ёсны сайтыг лавлана; нээлттэй сувагт утас/имэйл бичвэл автоматаар устгаж анхааруулна.

## Ажиллуулах заавар

1. **Discord Developer Portal тохиргоо:**
   - **Bot** хэсгээс `SERVER MEMBERS INTENT` болон `MESSAGE CONTENT INTENT` хоёуланг нь асаана.
   - `OAuth2 → URL Generator` дээр `bot` + `applications.commands` + `Administrator` сонгоод сервертээ урина.
   - Урьсны дараа Server Settings → Roles хэсэгт **ботын Role-ийг бусад өөрөө сонгодог Role-уудын дээр** байрлуулна уу.

2. **Суулгах ба ажиллуулах:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   # Зөвхөн .env байхгүй үед:
   cp -n .env.example .env
   ```
   `.env` дотор `DISCORD_TOKEN` болон `NVIDIA_API_KEY`-г оруулаад:
   ```bash
   python bot.py
   ```
   Дараа нь Discord дээр `/setup-server` командыг ажиллуулна уу.

## NVIDIA AI тохиргоо

[NVIDIA API Catalog](https://build.nvidia.com/)-оос API key үүсгэж `.env` файлын
`NVIDIA_API_KEY=` мөрөнд оруулна. Gemini key ажиллахгүй. Key-гээ чатад бүү нийтлээрэй.
Default model: `meta/llama-3.1-8b-instruct`; өөр model ашиглах бол `NVIDIA_MODEL`-д
NVIDIA Catalog дахь model ID-г бичнэ.
[Албан ёсны Chat Completions API](https://docs.api.nvidia.com/nim/reference/meta-llama-3_1-8b-infer)
ашиглана. Бот ердийн асуултад ерөнхий мэдлэгээр хариулж, хакатоны асуултад л мэдлэгийн сангийн баталгаатай мэдээллийг ашиглана. AI ярианы сүүлийн 10 мессежийг `bot_conversations.sqlite3` SQLite файлд төхөөрөмж дээр хадгалж, 15 минутын дараа устгана; энэ файл `.gitignore`-д орсон. Албан сайтын шинэчлэлийг хэрэглэгчид зааж өгнө; сайт руу автоматаар хүсэлт явуулдаггүй.

Ботыг дахин асаагаад `/setup-server` ажиллуулахад өмнөх нэртэй category, text,
voice сувгуудыг шинэ англи нэр рүү шилжүүлнэ; ID болон message history хадгалагдана.
Category болон voice нэрс Unicode serif фонттой; text нэрс emoji + `・` + англи slug загвартай.
Өмнө нийтлэгдсэн embed/message дахь хуучин нэрс автоматаар өөрчлөгдөхгүй.

Шалгах: `.venv/bin/python -m unittest discover -v`

Discord Developer Portal → Bot хэсэгт bot username-ийг `Tarvaga AI` гэж өөрчилбөл сервер бүрийн nickname болон бодит нэр ижил харагдана. Код серверийн nickname-ийг автоматаар тааруулахыг оролдоно.
