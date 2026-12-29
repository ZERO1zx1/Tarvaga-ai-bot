import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch

from aiohttp import web
from src import ai

LIST_REPLY = 'Хакатоны алхам:\n\n- Багаа бүрдүүлнэ.\n- Санаагаа сонгоно.\n- Төслөө танилцуулна.\n\nАсуулт байна уу?'
CODE_REPLY = 'Python дээр ингэж бичнэ:\n\n```python\nimport requests\n\nprint(requests.get(url, timeout=10).json())\n```\n\nТуршаад үзээрэй.'
ENGLISH_REPLY = 'You can register on the website and join solo.\n\nTeams have up to four people, so you can also find teammates later.'
# The reply a user actually received on Discord.
DRIFTED_REPLY = (
    'За, өөрийгөө ашиглаж болно. Хэрэв хакатоны талаарх асуулт байвал '
    'tarvaga.ai-geer yamar n uu? yamar n zaamar yamar n zov? '
    'tarvaga.ai-geer yamar n uu? yamar n zaamar yavar?\n\n'
    'Tarvaga AI — Mongol heltei AI tuslagch bna. Haraa asuult bichne uu?'
)
LOOP = 'хэтэрч, бүтээлчээр ажиллаж, ' * 30
LONG_START = 'Хакатон гэдэг нь програмчлал, дизайн, инженерийн салбарт ажилладаг хүмүүс цугладаг арга хэмжээ бөгөөд'


def reply(content, finish_reason='stop'):
    return {'choices': [{'message': {'content': content}, 'finish_reason': finish_reason}]}


class NvidiaTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.status = 200
        self.payload = {"choices": [{"message": {"content": "Сайн байна уу!"}}]}
        self.payloads = self.statuses = None  # optional per-call sequences, for retry tests
        self.request = None
        self.call_count = 0

        async def handler(request):
            self.call_count += 1
            self.request = await request.json()
            self.authorization = request.headers.get("Authorization")
            if self.payloads:
                payload = self.payloads[min(self.call_count - 1, len(self.payloads) - 1)]
            else:
                payload = self.payload
            status = self.statuses[min(self.call_count, len(self.statuses)) - 1] if self.statuses else self.status
            return web.json_response(payload, status=status)

        app = web.Application()
        app.router.add_post('/chat/completions', handler)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, '127.0.0.1', 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        self.config = patch.multiple(ai, NVIDIA_API_KEY='test-key', NVIDIA_BASE_URL=f'http://127.0.0.1:{port}', NVIDIA_MODEL='test-model', _RATE_LIMIT_WAITS=(0, 0))
        self.config.start()

    async def asyncTearDown(self):
        self.config.stop()
        await self.runner.cleanup()

    async def test_answer_sends_system_context_and_bearer_key(self):
        self.assertEqual(await ai.ask_hackathon_ai('When?'), 'Сайн байна уу!')
        self.assertEqual(self.authorization, 'Bearer test-key')
        self.assertEqual(self.request['model'], 'test-model')
        system, question = self.request['messages']
        self.assertEqual(system['role'], 'system')
        self.assertIn(ai.KNOWLEDGE_BASE, system['content'])
        self.assertEqual(question, {'role': 'user', 'content': ai._with_reading_help('When?')})
        self.assertEqual(self.request['chat_template_kwargs'], {'thinking': False, 'enable_thinking': False})

    async def test_missing_key_does_not_send_request(self):
        with patch.object(ai, 'NVIDIA_API_KEY', ''):
            self.assertIn('NVIDIA_API_KEY', await ai.ask_hackathon_ai('test'))
        self.assertIsNone(self.request)

    async def test_rate_limit_and_auth_errors(self):
        for status, expected in [(429, '⏳'), (401, '🔑'), (403, '🔑'), (500, '⚠️')]:
            self.status = status
            self.assertIn(expected, await ai.ask_hackathon_ai('test'))

    async def test_rate_limit_is_retried_before_giving_up(self):
        self.statuses = [429, 200]
        self.assertEqual(await ai.ask_hackathon_ai('test'), 'Сайн байна уу!')
        self.assertEqual(self.call_count, 2)
        self.call_count, self.statuses = 0, [429]
        self.assertIn('⏳', await ai.ask_hackathon_ai('test'))
        self.assertEqual(self.call_count, 3)

    async def test_empty_and_malformed_responses(self):
        for payload in [{}, {'choices': []}, {'choices': [{'message': {'content': None}}]}]:
            self.payload = payload
            self.assertIn('support-ticket', await ai.ask_hackathon_ai('test'))

    async def test_long_answer_is_preserved(self):
        # Cyrillic, not Latin: a long answer that happens to be one repeated
        # character shouldn't be mistaken for script drift or a repeated phrase.
        self.payload['choices'][0]['message']['content'] = 'ба' * 1100
        answer = await ai.ask_hackathon_ai('test')
        self.assertEqual(len(answer), 2200)
        self.assertIsInstance(answer, ai.AIAnswer)

    async def test_private_information_never_reaches_provider(self):
        for question, history in [
            ('Email me at person@example.com', None),
            ('Call 99112233', None),
            ('continue', [{'role': 'user', 'content': 'person@example.com'}]),
        ]:
            self.assertIn('🛡️', await ai.ask_hackathon_ai(question, conversation=history))
            self.assertIsNone(self.request)

    async def test_conversation_is_sent_before_current_question(self):
        history = [{'role': 'user', 'content': 'hello'}, {'role': 'assistant', 'content': 'hi'}]
        await ai.ask_hackathon_ai('continue', conversation=history)
        self.assertEqual(self.request['messages'][1:-1], history)
        self.assertEqual(self.request['messages'][-1], {'role': 'user', 'content': ai._with_reading_help('continue')})

    async def test_clean_reply_is_sent_unchanged_without_retry(self):
        for text in (LIST_REPLY, CODE_REPLY, ENGLISH_REPLY):
            self.call_count = 0
            self.payload = reply(text)
            answer = await ai.ask_hackathon_ai('test')
            self.assertEqual(answer, text)
            self.assertIsInstance(answer, ai.AIAnswer)
            self.assertEqual(self.call_count, 1)

    async def test_garbled_word_is_retried(self):
        self.payloads = [reply('Шинэ мэдээgarva удахгүй гарна.'), reply(LIST_REPLY)]
        self.assertEqual(await ai.ask_hackathon_ai('test'), LIST_REPLY)
        self.assertEqual(self.call_count, 2)

    def test_clock_names_the_weekdays_in_mongolian(self):
        clock = ai._clock(datetime(2026, 12, 31, 14, 5))
        self.assertIn('2026-12-31 14:05, Пүрэв гараг (Thursday)', clock)
        self.assertIn('Tomorrow is 2027-01-01, Баасан гараг (Friday)', clock)

    async def test_prompt_knows_the_server_and_has_no_empty_slots(self):
        await ai.ask_hackathon_ai('guild id?', guild=SimpleNamespace(name='Test', id=42), notes='- yg = яг', recent='Бат: sain uu')
        system = self.request['messages'][0]['content']
        self.assertIn('guild ID 42', system)
        self.assertIn('- yg = яг', system)
        self.assertIn('Бат: sain uu', system)
        self.assertNotRegex(system, r'\{(facts|model|now|memory|recent)\}')

    async def test_note_to_self_is_never_shown(self):
        self.payload = reply(f'<meaning>Сэр. Мэндэлж байна.</meaning>\n\n{LIST_REPLY}')
        self.assertEqual(await ai.ask_hackathon_ai('ser'), LIST_REPLY)
        self.payloads = [reply('<meaning>дуусаагүй тэмдэглэл', 'length'), reply(LIST_REPLY)]
        self.assertEqual(await ai.ask_hackathon_ai('ser'), LIST_REPLY)

    async def test_looping_or_drifted_reply_is_asked_again(self):
        for bad in (LOOP, f'{LONG_START} {LOOP}', DRIFTED_REPLY):
            self.call_count = 0
            self.payloads = [reply(bad, 'length'), reply(LIST_REPLY)]
            self.assertEqual(await ai.ask_hackathon_ai('test'), LIST_REPLY)
            self.assertEqual(self.call_count, 2)

    async def test_falls_back_when_every_attempt_loops(self):
        self.payload = reply(LOOP)
        self.assertIn('support-ticket', await ai.ask_hackathon_ai('test'))
        self.assertEqual(self.call_count, 3)

    async def test_latin_reply_is_still_sent_when_every_attempt_looks_drifted(self):
        self.payload = reply(DRIFTED_REPLY)
        self.assertEqual(await ai.ask_hackathon_ai('latinaar bich'), DRIFTED_REPLY)


class RepetitionTrimTests(unittest.TestCase):
    def test_normal_replies_are_returned_byte_for_byte(self):
        bullets = '\n'.join(f'- Зүйл {i}: энгийн тайлбар.' for i in range(10))
        for text in ('Богино хариулт.', LIST_REPLY, CODE_REPLY, ENGLISH_REPLY, bullets):
            self.assertEqual(ai._trim_degenerate_repetition(text), text)

    def test_cuts_before_loop_and_keeps_line_breaks(self):
        start = LONG_START + ':\n\n- Нэгдүгээр зүйл.\n- Хоёрдугаар зүйл.'
        self.assertEqual(ai._trim_degenerate_repetition(f'{start}\n\n{LOOP}'), start)

    def test_returns_empty_when_loop_starts_immediately(self):
        self.assertEqual(ai._trim_degenerate_repetition(LOOP), '')


class ScriptDriftTests(unittest.TestCase):
    def test_detects_the_reported_reply(self):
        self.assertTrue(ai._has_script_drift(DRIFTED_REPLY))

    def test_ignores_mongolian_english_code_and_names(self):
        for text in [
            LIST_REPLY,
            CODE_REPLY,
            ENGLISH_REPLY,
            'You can choose from three tracks:\n\n'
            '1. **Digital & AI** — software, web, data, AI-based solutions  \n'
            '2. **Invention & Engineering** — robotics, hardware, physical prototypes  \n'
            '3. **Open Innovation** — education, society, environment, everyday problems  \n\n'
            '**No, coding is not required.** The main requirement is to present the problem clearly.',
            'Чиглэл: Digital & AI / Invention & Engineering / Open Innovation байна.',
            'Та Tarvaga AI-аас хакатоны талаар асууж болно.',
            'Бүртгүүлэх холбоос:\n\nhttps://example.com/hackathon/register/team',
            'Санал болгох технологи:\n- Frontend: React, TypeScript, Tailwind CSS\n- Backend: FastAPI, PostgreSQL',
        ]:
            self.assertFalse(ai._has_script_drift(text), text)
