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
            self.assertEqual(groups,{"community":{"roll","coin","choose","server","timestamp","calc"},"communitymod":{"timeout"}})
            self.assertTrue(bot.tree.get_command("communitymod").get_command("timeout").default_permissions.moderate_members)
    def test_dice_boundaries(self):
        with patch.object(c,"randbelow",side_effect=lambda n:n-1):
            self.assertEqual(c.dice_total(10,100),(1000,[100]*10))
        for n,s in [(0,6),(11,6),(2,1),(1,101)]:
            with self.assertRaises(ValueError):c.dice_total(n,s)
    def test_choose_option_uniform_index_and_validation(self):
        for index, expected in enumerate(("tea", "coffee", "water")):
            with patch.object(c, "randbelow", return_value=index) as rng:
                self.assertEqual(c.choose_option(" tea |coffee| water "), expected)
                rng.assert_called_once_with(3)
        for raw in ("one", "x|", "x||y", "x|X", "é|e\u0301", "x|y\nZ", "x|y\u202e", "x|" + "a"*81,
                    "|".join(str(i) for i in range(11)), "x|" + "a"*1001):
            with self.subTest(raw=raw[:100]):
                with self.assertRaises(ValueError):c.choose_option(raw)

    async def test_choose_response_private_and_safe(self):
        i=N(response=N(send_message=AsyncMock()))
        with patch.object(c, "randbelow", return_value=0):
            await c.Community.choose.callback(c.Community(),i,"@everyone **bold** | tea")
        args, kwargs = i.response.send_message.await_args
        self.assertIn("@\u200beveryone", args[0])
        self.assertIn("\\*\\*bold", args[0])
        self.assertTrue(kwargs["ephemeral"])
        self.assertTrue(kwargs["suppress_embeds"])
        self.assertEqual(kwargs["allowed_mentions"].to_dict(), {"parse":[]})
        i.response.send_message.reset_mock()
        await c.Community.choose.callback(c.Community(),i,"one")
        self.assertTrue(i.response.send_message.await_args.kwargs["ephemeral"])

    def test_timestamp_offset_conversion(self):
        for date, offset, expected in (
            ("1970-01-01 00:00", "+00:00", 0),
            ("1970-01-01 05:30", "+05:30", 0),
            ("1970-01-01 00:00", "-04:00", 14400),
            ("2000-01-01 05:45", "+05:45", 946684800),
            ("1999-12-31 20:00", "-04:00", 946684800),
            ("2000-01-01 14:00", "+14:00", 946684800),
        ):
            with self.subTest(date=date, offset=offset):
                self.assertEqual(c.timestamp_epoch(date, offset), expected)
        self.assertEqual(c.timestamp_epoch("2000-01-01 00:00"), 946684800)

    def test_timestamp_invalid_input(self):
        for date, offset in (
            ("2026-2-03 10:00", "+00:00"), ("2026-02-30 10:00", "+00:00"),
            ("2026-12-27 24:00", "+00:00"), ("2026-12-27 10:00", "IST"),
            ("2026-12-27 10:00", "+14:01"), ("2026-12-27 10:00", "-15:00"),
            ("2026-12-27 10:00", "+05:60"), ("2026-12-27 10:00", "+5:30"),
            ("1970-01-01 00:00", "+05:30"), ("2099-12-31 23:59", "-01:00"),
            ("1969-12-31 23:59", "-01:00"), ("2100-01-01 00:00", "+01:00"),
        ):
            with self.subTest(date=date, offset=offset):
                with self.assertRaises(ValueError):
                    c.timestamp_epoch(date, offset)

    async def test_timestamp_response(self):
        i=N(response=N(send_message=AsyncMock()))
        await c.Community.timestamp.callback(c.Community(),i,"2000-01-01 05:30","+05:30")
        actual=i.response.send_message.await_args
        self.assertIn("<t:946684800:F>",actual.args[0])
        self.assertIn("`<t:946684800:R>`",actual.args[0])
        self.assertTrue(actual.kwargs["ephemeral"])
        self.assertEqual(actual.kwargs["allowed_mentions"].to_dict(),{"parse":[]})
        i.response.send_message.reset_mock()
        await c.Community.timestamp.callback(c.Community(),i,"invalid","+00:00")
        self.assertIn("Use a valid",i.response.send_message.await_args.args[0])

    def test_calc_precedence_exactness_and_bounded_output(self):
        for raw, expected in (("2 + 3 * 4", "14"), ("(2+3)*4", "20"),
                ("0.1 + 0.2", "0.3"), ("-3/8", "-0.375"),
                ("1/40", "0.025"), ("7 / -2", "-3.5"),
                ("12/3/2", "2"), ("12.500 + 0.5", "13"),
                ("(2 + 3) / 4", "1.25"), ("1/3", "1/3 (approx. 0.333333333333)")):
            with self.subTest(raw=raw):
                self.assertEqual(c.calculate_expression(raw), expected)

    def test_calc_rejects_invalid_or_unbounded_input(self):
        for raw in ("", " ", "1 2", "01 1", "1..2", ".5", "1.", "2**4", "2//4", "2(3)",
                    "1/0", "1/(-0)", "open('x')", "__import__('os')", "1e9", "NaN", "1+💣",
                    "1\n+2", "1;2", "()" , "(1+2", "1+2)", "1+", "9999999999999",
                    "("*9+"1"+")"*9, "1+"*30+"1", "999999999999*"*5+"999999999999",
                    "1"*129):
            with self.subTest(raw=raw[:80]):
                with self.assertRaises(ValueError):c.calculate_expression(raw)

    async def test_calc_private_response_and_validation(self):
        i=N(response=N(send_message=AsyncMock()))
        await c.Community.calc.callback(c.Community(),i,"(24+6)/3")
        a=i.response.send_message.await_args
        self.assertEqual(a.args[0],"Result: `10`")
        self.assertTrue(a.kwargs["ephemeral"])
        self.assertEqual(a.kwargs["allowed_mentions"].to_dict(),{"parse":[]})
        i.response.send_message.reset_mock()
        await c.Community.calc.callback(c.Community(),i,"1/0")
        a=i.response.send_message.await_args
        self.assertEqual(a.args[0],"Cannot divide by zero.")
        self.assertTrue(a.kwargs["ephemeral"])
        self.assertEqual(a.kwargs["allowed_mentions"].to_dict(),{"parse":[]})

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
