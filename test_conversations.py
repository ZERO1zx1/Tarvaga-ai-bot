import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import bot


class ConversationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        config = patch.object(bot, 'CONVERSATION_DB_PATH', Path(self.directory.name) / 'test.sqlite3')
        config.start()
        self.addCleanup(config.stop)

    def test_history_is_isolated_and_ordered(self):
        bot._save_conversation_turn(1, 2, 3, 'question', 'answer')
        self.assertEqual(bot._load_conversation_history(1, 2, 3), [
            {'role': 'user', 'content': 'question'},
            {'role': 'assistant', 'content': 'answer'},
        ])
        for scope in [(9, 2, 3), (1, 9, 3), (1, 2, 9)]:
            self.assertEqual(bot._load_conversation_history(*scope), [])

    def test_history_keeps_only_last_five_turns(self):
        for index in range(8):
            bot._save_conversation_turn(1, 2, 3, str(index), 'answer')
        history = bot._load_conversation_history(1, 2, 3)
        self.assertEqual(len(history), 10)
        self.assertEqual(history[0]['content'], '3')
        self.assertEqual(history[-2]['content'], '7')

    def test_expired_history_is_deleted(self):
        with patch.object(bot.time, 'time', return_value=1000):
            bot._save_conversation_turn(1, 2, 3, 'question', 'answer')
        with patch.object(bot.time, 'time', return_value=1901):
            self.assertEqual(bot._load_conversation_history(1, 2, 3), [])


class SlashHistoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_slash_loads_and_saves_scoped_history(self):
        interaction = SimpleNamespace(
            guild=SimpleNamespace(id=1), channel_id=2, user=SimpleNamespace(id=3),
            response=SimpleNamespace(defer=AsyncMock()),
            followup=SimpleNamespace(send=AsyncMock()),
        )
        history = [{'role': 'user', 'content': 'previous'}]
        with patch.dict(bot._last_asked, {}, clear=True), patch.object(
            bot, '_load_conversation_history', return_value=history,
        ) as load, patch.object(bot, '_save_conversation_turn') as save, patch.object(
            bot, 'ask_hackathon_ai', new=AsyncMock(return_value=bot.AIAnswer('answer')),
        ) as ai:
            await bot.ask_slash.callback(interaction, 'question')
        load.assert_called_once_with(1, 2, 3)
        ai.assert_awaited_once_with('question', interaction.guild, history)
        save.assert_called_once_with(1, 2, 3, 'question', 'answer')


class ChatFlowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        bot._last_asked.clear()
        bot._active_users.clear()

    async def test_service_notice_is_not_saved(self):
        send = AsyncMock()
        with patch.object(bot, '_load_conversation_history', return_value=[]), patch.object(
            bot, 'ask_hackathon_ai', new=AsyncMock(return_value='service unavailable'),
        ), patch.object(bot, '_save_conversation_turn') as save:
            await bot.respond_to_question('hello', None, 2, 3, send)
        save.assert_not_called()
        send.assert_awaited_once_with('service unavailable')
        self.assertNotIn(3, bot._active_users)

    async def test_full_answer_delivered_and_saved(self):
        answer = bot.AIAnswer(('Монгол хэлээр тайлбар.\n' * 300))
        send = AsyncMock()
        with patch.object(bot, '_load_conversation_history', return_value=[]), patch.object(
            bot, 'ask_hackathon_ai', new=AsyncMock(return_value=answer),
        ), patch.object(bot, '_save_conversation_turn') as save:
            await bot.respond_to_question('hello', None, 2, 3, send)
        chunks = [call.args[0] for call in send.await_args_list]
        self.assertEqual(''.join(chunks), answer)
        self.assertTrue(all(0 < len(chunk) <= 1900 for chunk in chunks))
        save.assert_called_once_with(0, 2, 3, 'hello', answer)

    async def test_busy_user_does_not_call_provider(self):
        bot._active_users.add(3)
        send = AsyncMock()
        with patch.object(bot, 'ask_hackathon_ai', new=AsyncMock()) as ai:
            await bot.respond_to_question('hello', None, 2, 3, send)
        ai.assert_not_awaited()
        send.assert_awaited_once_with(bot.BUSY_MESSAGE)

    async def test_delivery_failure_releases_user_without_saving(self):
        with patch.object(bot, '_load_conversation_history', return_value=[]), patch.object(
            bot, 'ask_hackathon_ai', new=AsyncMock(return_value=bot.AIAnswer('answer')),
        ), patch.object(bot, '_save_conversation_turn') as save:
            with self.assertRaises(RuntimeError):
                await bot.respond_to_question('hello', None, 2, 3, AsyncMock(side_effect=RuntimeError))
        save.assert_not_called()
        self.assertNotIn(3, bot._active_users)

    async def test_invalid_questions_do_not_call_provider(self):
        with patch.object(bot, 'ask_hackathon_ai', new=AsyncMock()) as ai:
            for question in ['', 'a' * 4001, 'person@example.com']:
                await bot.respond_to_question(question, None, 2, 3, AsyncMock())
        ai.assert_not_awaited()

    async def test_forget_is_scoped_and_private(self):
        interaction = SimpleNamespace(
            guild=SimpleNamespace(id=1), channel_id=2, user=SimpleNamespace(id=3),
            response=SimpleNamespace(defer=AsyncMock()), followup=SimpleNamespace(send=AsyncMock()),
        )
        with patch.object(bot, '_clear_conversation_history') as clear:
            await bot.forget_slash.callback(interaction)
        clear.assert_called_once_with(1, 2, 3)
        interaction.response.defer.assert_awaited_once_with(ephemeral=True)
        self.assertTrue(interaction.followup.send.call_args.kwargs['ephemeral'])


class ForgetStorageTests(ConversationTests):
    def test_forget_preserves_other_users_and_channels(self):
        for scope in [(1, 2, 3), (1, 2, 4), (1, 5, 3)]:
            bot._save_conversation_turn(*scope, 'q' * 2000, 'a' * 5000)
        self.assertEqual(len(bot._load_conversation_history(1, 2, 3)[1]['content']), 5000)
        bot._clear_conversation_history(1, 2, 3)
        self.assertEqual(bot._load_conversation_history(1, 2, 3), [])
        self.assertEqual(len(bot._load_conversation_history(1, 2, 4)), 2)
        self.assertEqual(len(bot._load_conversation_history(1, 5, 3)), 2)
