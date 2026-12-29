import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from src.server_blueprint import LEGACY_NAMES, ROLE_SPECS, provision_server


class Channel:
    def __init__(self, name, channel_id):
        self.name = name
        self.id = channel_id
        self.edit = AsyncMock(side_effect=self.update)
        self.send = AsyncMock()

    async def update(self, **kwargs):
        for key, value in kwargs.items():
            if key != 'reason':
                setattr(self, key, value)
        return self


class MigrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_existing_channels_keep_ids_and_second_setup_creates_nothing(self):
        categories, texts, voices = [], [], []
        for index, (new, old) in enumerate(LEGACY_NAMES.items()):
            group = categories if new.startswith('✦') else voices if any(x in new for x in ('𝐋𝐨𝐛𝐛𝐲', '𝐓𝐞𝐚𝐦', '𝐌𝐞𝐧𝐭𝐨𝐫')) else texts
            group.append(Channel(old, index + 100))
        roles = [Channel(spec['name'], index) for index, spec in enumerate(ROLE_SPECS)]
        guild = SimpleNamespace(
            categories=categories, text_channels=texts, voice_channels=voices,
            roles=roles, default_role=Channel('@everyone', 0), me=Channel('bot', 99),
            create_category=AsyncMock(), create_text_channel=AsyncMock(),
            create_voice_channel=AsyncMock(), create_role=AsyncMock(),
        )
        expected_ids = {new: ch.id for new, old in LEGACY_NAMES.items()
                        for ch in categories + texts + voices if ch.name == old}
        _, meta = await provision_server(guild)
        for ch in categories + texts + voices:
            self.assertEqual(ch.id, expected_ids[ch.name])
            ch.send.assert_not_called()
        self.assertEqual(meta['role_channel_new'], 0)
        self.assertEqual(meta['ticket_channel_new'], 0)
        log, _ = await provision_server(guild)
        self.assertEqual(log, [])
        for create in (guild.create_category, guild.create_text_channel, guild.create_voice_channel, guild.create_role):
            create.assert_not_called()
