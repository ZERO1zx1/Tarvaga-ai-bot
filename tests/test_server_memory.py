import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord

from src.server_memory import LEARN_EVERY, ServerMemory, _is_public, recent_chat

ME = SimpleNamespace(bot=True, display_name="Bot")


class Channel:
    def __init__(self, texts=(), public=True, readable=True):
        self.guild = SimpleNamespace(id=1, default_role=None)
        self.public, self.readable, self.after = public, readable, "not read"
        self.messages = [self.message(t) if isinstance(t, str) else self.message(*t) for t in texts]

    def message(self, text, author=None):
        author = author or SimpleNamespace(bot=False, display_name="Бат")
        return SimpleNamespace(author=author, content=text, clean_content=text, channel=self, guild=self.guild)

    def permissions_for(self, role):
        return SimpleNamespace(view_channel=self.public)

    async def history(self, limit, before=None, after=None, oldest_first=False):
        self.after = after
        if not self.readable:
            raise discord.Forbidden(SimpleNamespace(status=403, reason="no"), "no access")
        for message in list(reversed(self.messages))[:limit]:
            yield message


class ServerMemoryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "memory.db"
        self.ask = AsyncMock(return_value="- yg = яг")
        self.memory = ServerMemory(self.path, self.ask)

    async def finish(self):
        await asyncio.gather(*self.memory._tasks)

    def sent(self):
        return self.ask.await_args.args[0][1]["content"]

    async def test_learns_after_enough_messages_and_saves_only_the_notes(self):
        channel = Channel()
        for i in range(LEARN_EVERY):
            self.ask.assert_not_awaited()
            self.memory.notice(channel.message(f"yg nuuts yaria {i}"))
        await self.finish()
        self.ask.assert_awaited_once()
        self.assertIn("yg nuuts yaria 0 [яг нууц яриа 0]", self.sent())
        self.assertNotIn("Бат", self.sent())
        self.assertEqual(self.memory.load(1)[0], "- yg = яг")
        self.assertNotIn(b"nuuts", self.path.read_bytes())
        self.assertFalse(self.memory.pending.get(1))

    async def test_ignores_private_channels_bots_and_contact_details(self):
        self.memory.notice(Channel(public=False).message("nuuts"))
        self.memory.notice(Channel().message("bot yaria", ME))
        self.memory.notice(Channel().message("utas 99112233"))
        self.memory.notice(Channel().message("mail a@b.mn"))
        self.memory.notice(Channel().message("<@123>"))
        self.assertFalse(self.memory.pending.get(1))

    async def test_failed_update_keeps_the_old_notes(self):
        self.memory.save(1, "хуучин")
        self.ask.side_effect = RuntimeError
        self.memory.pending[1] = ["a"] * LEARN_EVERY
        await self.memory.learn(1)
        self.assertEqual(self.memory.load(1)[0], "хуучин")
        self.assertEqual(self.memory._busy, set())

    async def test_catch_up_reads_only_public_readable_channels_once(self):
        public = Channel([f"sain uu {i}" for i in range(LEARN_EVERY)] + [("bot", ME), "utas 99112233"])
        private, locked = Channel(["nuuts"], public=False), Channel(["x"], readable=False)
        guild = SimpleNamespace(id=1, text_channels=[public, private, locked])
        self.memory.start([guild])
        self.memory.start([guild])
        await self.finish()
        self.ask.assert_awaited_once()
        self.assertLess(self.sent().index("sain uu 0"), self.sent().index("sain uu 24"))
        self.assertNotIn("99112233", self.sent())
        self.assertEqual(private.after, "not read")

    async def test_cleared_memory_does_not_come_back_after_a_restart(self):
        self.memory.save(1, "хуучин")
        self.memory.clear(1)
        self.assertEqual(self.memory.load(1)[0], "")
        channel = Channel(["neg", "hoyor"])
        await self.memory.catch_up(SimpleNamespace(id=1, text_channels=[channel]))
        self.assertIsNotNone(channel.after)
        self.ask.assert_not_awaited()

    async def test_recent_chat_is_in_order_and_marks_the_bot(self):
        channel = Channel(["neg", ("hariult", ME), ("busad bot", SimpleNamespace(bot=True, display_name="X")), "utas 99112233", "hoyor"])
        self.assertEqual(await recent_chat(channel, ME), "Бат: neg [нэг]\nYou: hariult [хариулт]\nБат: hoyor [хоёр]")
        self.assertEqual(await recent_chat(Channel(["x"], readable=False), ME), "")
        self.assertNotIn("nuuts", await recent_chat(Channel(["nuuts"], public=False), ME))

    def test_private_threads_are_not_public(self):
        """Support tickets are private threads in a public channel, and Discord reports that channel's permissions for them."""
        thread = Mock(spec=discord.Thread)
        thread.permissions_for.return_value = SimpleNamespace(view_channel=True)
        for private, parent, public in ((True, "channel", False), (False, None, False), (False, "channel", True)):
            thread.is_private.return_value, thread.parent = private, parent
            self.assertEqual(_is_public(thread), public)

    async def test_erasing_during_an_update_wins(self):
        async def admin_erases_meanwhile(messages):
            self.memory.clear(1)
            return "- хуучин яриа"

        self.ask.side_effect = admin_erases_meanwhile
        self.memory.pending[1] = ["a"] * LEARN_EVERY
        await self.memory.learn(1)
        self.assertEqual(self.memory.load(1)[0], "")

    async def test_broken_storage_does_not_stop_replies(self):
        memory = ServerMemory(self.path.parent, self.ask)  # a folder cannot be opened as a database
        self.assertEqual(await memory.notes_for(SimpleNamespace(id=1)), "")
        self.assertEqual(await memory.notes_for(None), "")


if __name__ == "__main__":
    unittest.main()
