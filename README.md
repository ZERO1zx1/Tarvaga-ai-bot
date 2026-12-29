# Tarvaga AI — Hack The Darkhan 2027 Discord Bot

Дарханы Хакатон 2027 арга хэмжээнд зориулсан мэргэжлийн түвшний Discord сервер тохируулагч болон AI туслах бот.

## Онцлогууд
- **Мэргэжлийн серверийн бүтэц (`/setup-server`):** Unicode small-caps / serif фонт, симбол бүхий category, суваг, role-ууд болон нарийвчилсан `PermissionOverwrite` (Read-only мэдээлэл, Staff-only нууц бүс, Private Ticket суваг).
- **Reaction Role & Button Panel (`#🎭・choose-roles`):** Товч дарах болон эможи (`✅`, `💻`, `⚙️`, `💡`, `👀`) дарах аль ч аргаар Role авах/хасах (бот унтарч ассан ч хэвийн ажиллана).
- **Хувийн тусламжийн Ticket (`#🎫・support-ticket`):** Зөвхөн тухайн оролцогч + `Organizer` + `Safeguarding` харах Private Thread үүсгэнэ.
- **Албан ёсны зарлалын систем (`/announce`):** Гарчиг, шошго, Role ping-тэй гоёмсог embed зарлал нийтэлж, `#🔒・bot-logs` руу бүртгэнэ.
- **Найрсаг ерөнхий AI туслах & Хүүхэд хамгаалал (`#🤖・ai-support`, `/ask`):** Ерөнхий асуултад AI-ийн мэдлэгээр хариулж, хакатоны асуултад `data/knowledge_base.md` болон албан ёсны сайтыг лавлана; нээлттэй сувагт утас/имэйл бичвэл автоматаар устгаж анхааруулна.

## Файлын бүтэц

```
bot.py                    Эхлүүлэх файл: Discord event болон slash командууд
src/
  config.py               .env тохиргоо
  ai.py                   NVIDIA руу асуух, хариуг шалгах
  latin.py                Латинаар бичсэн монголыг кирилл болгох
  chat.py                 Асуулт-хариултын урсгал, хүлээх хугацаа
  conversations.py        Ярианы түүх (SQLite)
  privacy.py              Утас, имэйл илрүүлэх
  views.py                Role, ticket товчнууд, welcome карт
  discord_utils.py        Role хайх, лог бичих
  server_blueprint.py     Серверийн суваг, role-ийн бүтэц
data/knowledge_base.md    Хакатоны мэдлэгийн сан
data/system_prompt.txt    Ботын зан чанар, ярих хэв маяг
tests/                    Автомат тестүүд
```

`bot.py`-г үндсэн хавтсанд нь үлдээнэ: Railway түүгээр ботыг эхлүүлдэг.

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
Default model: `qwen/qwen4-35b-a3b`; өөр model ашиглах бол
`NVIDIA_MODEL`-д NVIDIA Catalog дахь **одоо идэвхтэй** model ID-г бичнэ — Catalog
загваруудыг тогтмол "end of life" болгодог тул хуучин ID (жишээ нь
`meta/llama-3.1-8b-instruct`, `nvidia/nemotron-3-ultra-550b-a55b`) алдаа өгч эхэлбэл
[build.nvidia.com](https://build.nvidia.com/) дээрх идэвхтэй жагсаалтаас шинэ ID сонгоорой.
"Reasoning" загварууд `chat_template_kwargs` параметргүйгээр удаан бодож, заримдаа хоосон
хариу өгдөг тул `src/ai.py` `enable_thinking: false` (Qwen), `thinking: false` (Nemotron)
хоёрыг үргэлж хамт дамжуулдаг.
[Албан ёсны Chat Completions API](https://docs.api.nvidia.com/nim/reference/)
ашиглана. Бот ердийн асуултад ерөнхий мэдлэгээр хариулж, хакатоны асуултад л мэдлэгийн сангийн баталгаатай мэдээллийг ашиглана. AI ярианы сүүлийн 10 мессежийг `data/bot_conversations.sqlite3` SQLite файлд төхөөрөмж дээр хадгалж, 15 минут өнгөрсөн мөрүүдийг дараагийн цэвэрлэгээгээр устгана; энэ файл `.gitignore`-д орсон. Албан сайтын шинэчлэлийг хэрэглэгчид зааж өгнө; сайт руу автоматаар хүсэлт явуулдаггүй.

Ботыг дахин асаагаад `/setup-server` ажиллуулахад өмнөх нэртэй category, text,
voice сувгуудыг шинэ англи нэр рүү шилжүүлнэ; ID болон message history хадгалагдана.
Category болон voice нэрс Unicode serif фонттой; text нэрс emoji + `・` + англи slug загвартай.
Өмнө нийтлэгдсэн embed/message дахь хуучин нэрс автоматаар өөрчлөгдөхгүй.

Шалгах: `.venv/bin/python -m unittest discover tests -v`

Discord Developer Portal → Bot хэсэгт bot username-ийг `Tarvaga AI` гэж өөрчилбөл сервер бүрийн nickname болон бодит нэр ижил харагдана. Код серверийн nickname-ийг автоматаар тааруулахыг оролдоно.

## AI чат ашиглах

- `/ask question:...`, AI сувагт бичих, эсвэл ботыг mention хийж асууна.
- Нэг сервер, суваг, хэрэглэгчийн сүүлийн 5 асуулт-хариултыг хамтад нь ашиглана.
  `/ask` болон энгийн чат ижил түүхтэй; бусад хэрэглэгч, сувгийн түүх холилдохгүй.
- `/forget` нь **энэ суваг дахь өөрийн** хадгалсан түүхийг арилгана. Discord дээрх
  мессежүүдийг устгахгүй. Хариулт боловсруулж байх үед дууссаны дараа ашиглана.
- Нэг хэрэглэгчийн асуултыг нэг нэгээр боловсруулна. Урт хариуг 1900 хүртэлх
  тэмдэгттэй хэсгүүдээр илгээнэ. AI хариулт дахь mention нь notification үүсгэхгүй.
- Асуулт 4000 тэмдэгтийн хязгаартай. Үйлчилгээний алдааны мэдэгдлийг түүхэнд
  хадгалахгүй. Загварын гаралтын хязгаарт хүрвэл үргэлжлүүлэхийг санал болгоно.
- Түүхийн мөр 15 минут өнгөрсний дараа дараагийн уншилт, хадгалалт эсвэл ботын
  эхлэл дээр цэвэрлэгдэнэ; яг 15 минутад ажиллах тусдаа таймер байхгүй.

Локал тестүүд Discord сервер болон NVIDIA үйлчилгээ рүү бодит хүсэлт илгээхгүй.
Өөрчлөлтийг идэвхжүүлэхдээ ажиллаж буй ботын процессыг дахин асаана. Шинэ
`/forget` команд эхлэл дээр sync хийгдэнэ.
