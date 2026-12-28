import unittest
from unittest.mock import patch

from aiohttp import web
import bot


class NvidiaTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.status = 200
        self.payload = {"choices": [{"message": {"content": "Сайн байна уу!"}}]}
        self.payloads = None  # optional per-call sequence, for retry tests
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
            return web.json_response(payload, status=self.status)

        app = web.Application()
        app.router.add_post('/chat/completions', handler)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, '127.0.0.1', 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        self.config = patch.multiple(bot, NVIDIA_API_KEY='test-key', NVIDIA_BASE_URL=f'http://127.0.0.1:{port}', NVIDIA_MODEL='test-model')
        self.config.start()

    async def asyncTearDown(self):
        self.config.stop()
        await self.runner.cleanup()

    async def test_answer_sends_system_context_and_bearer_key(self):
        self.assertEqual(await bot.ask_hackathon_ai('When?'), 'Сайн байна уу!')
        self.assertEqual(self.authorization, 'Bearer test-key')
        self.assertEqual(self.request['model'], 'test-model')
        self.assertEqual(self.request['messages'], [
            {'role': 'system', 'content': bot.SYSTEM_INSTRUCTION},
            {'role': 'user', 'content': 'When?'},
        ])

    async def test_missing_key_does_not_send_request(self):
        with patch.object(bot, 'NVIDIA_API_KEY', ''):
            self.assertIn('NVIDIA_API_KEY', await bot.ask_hackathon_ai('test'))
        self.assertIsNone(self.request)

    async def test_rate_limit_and_auth_errors(self):
        for status, expected in [(429, '⏳'), (401, '🔑'), (403, '🔑'), (500, '⚠️')]:
            self.status = status
            self.assertIn(expected, await bot.ask_hackathon_ai('test'))

    async def test_empty_and_malformed_responses(self):
        for payload in [{}, {'choices': []}, {'choices': [{'message': {'content': None}}]}]:
            self.payload = payload
            self.assertIn('support-ticket', await bot.ask_hackathon_ai('test'))

    async def test_long_answer_is_preserved(self):
        # Cyrillic, not Latin: a long answer that happens to be one repeated
        # character shouldn't be mistaken for script drift or a repeated phrase.
        self.payload['choices'][0]['message']['content'] = 'ба' * 1100
        answer = await bot.ask_hackathon_ai('test')
        self.assertEqual(len(answer), 2200)
        self.assertIsInstance(answer, bot.AIAnswer)

    async def test_private_information_never_reaches_provider(self):
        for question, history in [
            ('Email me at person@example.com', None),
            ('Call 99112233', None),
            ('continue', [{'role': 'user', 'content': 'person@example.com'}]),
        ]:
            self.assertIn('🛡️', await bot.ask_hackathon_ai(question, conversation=history))
            self.assertIsNone(self.request)

    async def test_conversation_is_sent_before_current_question(self):
        history = [{'role': 'user', 'content': 'hello'}, {'role': 'assistant', 'content': 'hi'}]
        await bot.ask_hackathon_ai('continue', conversation=history)
        self.assertEqual(self.request['messages'][1:-1], history)
        self.assertEqual(self.request['messages'][-1], {'role': 'user', 'content': 'continue'})

    async def test_degenerate_repetition_is_retried_and_recovers(self):
        looped = ('хэтэрч бүтээлчээр ажиллаж ' * 30).strip()
        self.payloads = [
            {'choices': [{'message': {'content': looped}, 'finish_reason': 'length'}]},
            {'choices': [{'message': {'content': 'Зөв, бодитой хариулт.'}, 'finish_reason': 'stop'}]},
        ]
        answer = await bot.ask_hackathon_ai('test')
        self.assertEqual(answer, 'Зөв, бодитой хариулт.')
        self.assertIsInstance(answer, bot.AIAnswer)
        self.assertEqual(self.call_count, 2)

    async def test_degenerate_repetition_on_retry_falls_back(self):
        self.payloads = [{'choices': [{'message': {'content': ('нэг хоёр гурав ' * 30).strip()}}]}]
        answer = await bot.ask_hackathon_ai('test')
        self.assertIn('support-ticket', answer)
        self.assertEqual(self.call_count, 2)

    async def test_script_drift_is_retried_and_recovers(self):
        drifted = 'yamar n zaamar yamar n zov? yamar n ve? yamar n baina?'
        self.payloads = [
            {'choices': [{'message': {'content': drifted}, 'finish_reason': 'stop'}]},
            {'choices': [{'message': {'content': 'Тийм, за. Хэрхэн туслах вэ?'}, 'finish_reason': 'stop'}]},
        ]
        answer = await bot.ask_hackathon_ai('test')
        self.assertEqual(answer, 'Тийм, за. Хэрхэн туслах вэ?')
        self.assertEqual(self.call_count, 2)


class RepetitionTrimTests(unittest.TestCase):
    def test_preserves_normal_text(self):
        text = 'Энэ бол энгийн, давтагдаагүй хариулт юм. Монгол хэлээр бичигдсэн.'
        self.assertEqual(bot._trim_degenerate_repetition(text), text)

    def test_cuts_before_a_looping_phrase(self):
        text = 'Эхлэл хэсэг зөв бичигдсэн байна. ' + ('хэтэрч бүтээлчээр ажиллаж ' * 20)
        trimmed = bot._trim_degenerate_repetition(text)
        self.assertTrue(text.startswith(trimmed))
        self.assertNotIn('хэтэрч бүтээлчээр ажиллаж хэтэрч бүтээлчээр ажиллаж', trimmed)

    def test_returns_empty_when_loop_starts_immediately(self):
        text = ('нэг хоёр гурав ' * 30).strip()
        self.assertEqual(bot._trim_degenerate_repetition(text), '')

    def test_short_text_is_never_trimmed(self):
        text = 'Богино хариулт.'
        self.assertEqual(bot._trim_degenerate_repetition(text), text)

    def test_markdown_bullets_are_not_false_positives(self):
        text = '\n'.join(f'- Зүйл {i}: энгийн тайлбар үргэлжлүүлэн бичив.' for i in range(10))
        self.assertEqual(bot._trim_degenerate_repetition(text), text)


class ScriptDriftTests(unittest.TestCase):
    def test_preserves_normal_mongolian_text(self):
        text = 'Энэ бол энгийн, зөв хариулт юм. Монгол хэлээр бичигдсэн.'
        self.assertEqual(bot._trim_script_drift(text), text)

    def test_known_brand_and_track_names_are_not_false_positives(self):
        for text in [
            'Чиглэл: Digital & AI / Invention & Engineering / Open Innovation байна.',
            'Та Tarvaga AI-аас хакатоны талаар асууж болно.',
            'Хакатон (hackathon) гэдэг нь код бичих, програмчлал гэсэн үгнээс гаралтай.',
        ]:
            self.assertEqual(bot._trim_script_drift(text), text)

    def test_cuts_before_romanized_mongolian_drift(self):
        text = (
            'За, өөрийгөө ашиглаж болно. Хэрэв хакатоны талаарх асуулт байвал '
            'tarvaga.ai-geer yamar n uu? yamar n zaamar yamar n zov? '
            'tarvaga.ai-geer yamar n uu? yamar n zaamar yavar?'
        )
        trimmed = bot._trim_script_drift(text)
        self.assertTrue(text.startswith(trimmed))
        self.assertNotIn('zaamar yamar n zov', trimmed)

    def test_returns_empty_when_drift_starts_immediately(self):
        text = 'yamar n zaamar yamar n zov? yamar n ve? yamar n baina?'
        self.assertEqual(bot._trim_script_drift(text), '')
