import unittest
from datetime import timedelta
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, patch
import discord
from discord.ext import commands
from cogs import community as c

def member(guild, mid, role, *, moderate=True, admin=False, bot=False, timeout=None):
    return N(guild=guild,id=mid,top_role=role,bot=bot,timed_out_until=timeout,
             guild_permissions=N(moderate_members=moderate,administrator=admin),timeout=AsyncMock())

class CommunityTests(unittest.IsolatedAsyncioTestCase):
    async def test_registration_without_login(self):
        bot=commands.Bot(command_prefix="!",intents=discord.Intents.none())
        async with bot:
            await c.setup(bot)
            groups={cmd.name:{sub.name for sub in cmd.commands} for cmd in bot.tree.get_commands()}
            self.assertEqual(groups,{"community":{"roll","coin","server","timestamp"},"communitymod":{"timeout"}})
            self.assertTrue(bot.tree.get_command("communitymod").get_command("timeout").default_permissions.moderate_members)
    def test_dice_boundaries(self):
        with patch.object(c,"randbelow",side_effect=lambda n:n-1):
            self.assertEqual(c.dice_total(10,100),(1000,[100]*10))
        for n,s in [(0,6),(11,6),(2,1),(1,101)]:
            with self.assertRaises(ValueError):c.dice_total(n,s)
    def test_timeout_guard_matrix(self):
        g=N(id=1,owner_id=99);a,t,b=member(g,2,5),member(g,3,1),member(g,4,8,bot=True)
        with patch.object(c.discord,"Member",N):
            self.assertIsNone(c.timeout_denial(g,a,t,b,1))
            denied=[(a,t,b,0),(a,t,b,61),(member(g,2,5,moderate=False),t,b,1),
                    (a,t,member(g,4,8,moderate=False),1),(a,member(g,99,1),b,1),
                    (a,member(g,3,1,admin=True),b,1),(a,member(g,3,1,bot=True),b,1),
                    (a,member(g,2,1),b,1),(a,member(g,4,1),b,1),(a,member(g,3,5),b,1),
                    (a,t,member(g,4,1),1),(a,member(N(id=2),3,1),b,1),
                    (a,member(g,3,1,timeout=discord.utils.utcnow()+timedelta(minutes=1)),b,1)]
            for actor,target,bot,minutes in denied:self.assertIsNotNone(c.timeout_denial(g,actor,target,bot,minutes))
    async def test_timeout_response_and_single_mutation(self):
        g=N(id=1,owner_id=99,roles=[],fetch_roles=AsyncMock(return_value=[]))
        a,t,b=member(g,2,5),member(g,3,1),member(g,4,8,bot=True)
        g.fetch_member=AsyncMock(side_effect=[a,t,b])
        i=N(guild=g,user=a,client=N(user=b),response=N(defer=AsyncMock(),send_message=AsyncMock()),
            edit_original_response=AsyncMock())
        with patch.object(c.discord,"Member",N):
            await c.CommunityModeration.timeout.callback(c.CommunityModeration(),i,t,5)
        t.timeout.assert_awaited_once();i.response.defer.assert_awaited_once()
        self.assertIn("applied",i.edit_original_response.await_args.kwargs["content"])
        t.timeout.reset_mock();g.fetch_member=AsyncMock(side_effect=[a,t,b]);a.guild_permissions.moderate_members=False
        with patch.object(c.discord,"Member",N):
            await c.CommunityModeration.timeout.callback(c.CommunityModeration(),i,t,5)
        t.timeout.assert_not_awaited();self.assertIn("permission",i.edit_original_response.await_args.kwargs["content"])
        g.fetch_roles=AsyncMock(return_value=[N(id=123,position=1,permissions=N(value=0))])
        a.guild_permissions.moderate_members=True;g.fetch_member=AsyncMock(side_effect=[a,t,b])
        with patch.object(c.discord,"Member",N):
            await c.CommunityModeration.timeout.callback(c.CommunityModeration(),i,t,5)
        t.timeout.assert_not_awaited();g.fetch_member.assert_not_awaited()
        self.assertIn("Role information changed",i.edit_original_response.await_args.kwargs["content"])
