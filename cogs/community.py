"""Independent stateless utilities, games, and moderation under MIT project terms."""
from datetime import datetime, timedelta, timezone
from re import fullmatch, findall
from fractions import Fraction
from decimal import Context, Decimal, localcontext
from secrets import randbelow
from unicodedata import category, normalize
import discord
from discord import app_commands
from discord.ext import commands


def dice_total(count: int, sides: int) -> tuple[int, list[int]]:
    if not 1 <= count <= 10 or not 2 <= sides <= 100:
        raise ValueError("Use 1–10 dice with 2–100 sides each.")
    values = [randbelow(sides) + 1 for _ in range(count)]
    return sum(values), values


def choose_option(raw: str) -> str:
    """Uniformly select from two to ten distinct, bounded plain-text choices."""
    if not isinstance(raw, str) or len(raw) > 1000:
        raise ValueError("Use 2–10 choices separated by |, each 1–80 characters.")
    options = [normalize("NFC", part.strip()) for part in raw.split("|")]
    if (not 2 <= len(options) <= 10 or any(
            not 1 <= len(value) <= 80 or any(category(ch) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for ch in value)
            for value in options)):
        raise ValueError("Use 2–10 choices separated by |, each 1–80 characters.")
    if len({value.casefold() for value in options}) != len(options):
        raise ValueError("Use distinct choices; repeated entries change the odds.")
    return options[randbelow(len(options))]


def timestamp_epoch(date_time: str, utc_offset: str = "+00:00") -> int:
    """Convert a bounded local date/time and explicit UTC offset; no external lookup."""
    if not isinstance(date_time, str) or not fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}", date_time):
        raise ValueError("Use YYYY-MM-DD HH:MM (1970–2099).")
    if not isinstance(utc_offset, str) or not fullmatch(r"[+-][0-9]{2}:[0-9]{2}", utc_offset):
        raise ValueError("Use a UTC offset like +05:30 or -04:00.")
    hours, minutes = int(utc_offset[1:3]), int(utc_offset[4:6])
    if minutes >= 60 or hours > 14 or (hours == 14 and minutes):
        raise ValueError("UTC offset must be within -14:00 to +14:00.")
    delta = timedelta(hours=hours, minutes=minutes)
    if utc_offset[0] == "-":
        delta = -delta
    instant = datetime.strptime(date_time, "%Y-%m-%d %H:%M").replace(tzinfo=timezone(delta))
    if not 1970 <= instant.year <= 2099 or not 1970 <= instant.astimezone(timezone.utc).year <= 2099:
        raise ValueError("Time must be within 1970–2099 in both local time and UTC.")
    return int(instant.timestamp())


def calculate_expression(raw: str) -> str:
    """Evaluate bounded exact arithmetic; no Python evaluation or names."""
    message = "Use up to 128 characters: numbers, +, -, *, / and parentheses."
    if not isinstance(raw, str) or not 1 <= len(raw) <= 128 or not fullmatch(r"[0-9.+*/() \t-]+", raw):
        raise ValueError(message)
    # Keep whitespace-separated numeric tokens distinct, never join digits.
    tokens = findall(r"[0-9]+(?:\.[0-9]+)?|[+*/().-]|[ \t]+", raw)
    tokens = [token for token in tokens if not token.isspace()]
    if not 1 <= len(tokens) <= 48:
        raise ValueError(message)
    pos = 0

    def bounded(value):
        if value.numerator.bit_length() > 128 or value.denominator.bit_length() > 128:
            raise ValueError("Result or intermediate number is too large.")
        return value

    def primary(depth):
        nonlocal pos
        if depth > 8 or pos >= len(tokens):
            raise ValueError(message)
        token = tokens[pos]
        pos += 1
        if token in ("+", "-"):
            value = primary(depth + 1)
            return value if token == "+" else -value
        if token == "(":
            value = expression(depth + 1)
            if pos >= len(tokens) or tokens[pos] != ")":
                raise ValueError(message)
            pos += 1
            return value
        if not fullmatch(r"[0-9]+(?:\.[0-9]+)?", token) or len(token.replace(".", "")) > 12:
            raise ValueError("Use ordinary numbers with at most 12 digits each.")
        return Fraction(token)

    def term(depth):
        nonlocal pos
        value = primary(depth)
        while pos < len(tokens) and tokens[pos] in ("*", "/"):
            op = tokens[pos]
            pos += 1
            other = primary(depth)
            if op == "/" and other == 0:
                raise ValueError("Cannot divide by zero.")
            value = bounded(value * other if op == "*" else value / other)
        return value

    def expression(depth):
        nonlocal pos
        value = term(depth)
        while pos < len(tokens) and tokens[pos] in ("+", "-"):
            op = tokens[pos]
            pos += 1
            other = term(depth)
            value = bounded(value + other if op == "+" else value - other)
        return value

    value = expression(0)
    if pos != len(tokens):
        raise ValueError(message)
    n, d = value.numerator, value.denominator
    if d == 1:
        return str(n)
    # Emit exact decimal when its finite form is short; all other results
    # preserve the exact fraction, with an explicitly approximate decimal.
    remaining, twos, fives = d, 0, 0
    while remaining % 2 == 0:
        remaining //= 2
        twos += 1
    while remaining % 5 == 0:
        remaining //= 5
        fives += 1
    places = max(twos, fives)
    if remaining == 1 and places <= 12:
        scaled = abs(n) * (10 ** places // d)
        digits = str(scaled).zfill(places + 1)
        return ("-" if n < 0 else "") + digits[:-places] + "." + digits[-places:]
    with localcontext(Context(prec=14)):
        approximation = format(Decimal(n) / Decimal(d), ".12g")
    return f"{n}/{d} (approx. {approximation})"


def timeout_denial(guild, actor, target, bot_member, minutes):
    if guild is None or not all(isinstance(m, discord.Member) for m in (actor, target, bot_member)):
        return "This action requires server members."
    if any(m.guild.id != guild.id for m in (actor, target, bot_member)):
        return "This action requires members of this server."
    if not 1 <= minutes <= 60:
        return "Choose a timeout between 1 and 60 minutes."
    if not actor.guild_permissions.moderate_members or not bot_member.guild_permissions.moderate_members:
        return "Both you and the bot need Moderate Members permission."
    if target.id in (actor.id, bot_member.id, guild.owner_id) or target.bot or target.guild_permissions.administrator:
        return "That member cannot be timed out."
    if actor.id != guild.owner_id and actor.top_role <= target.top_role:
        return "The target must have a lower role than yours."
    if bot_member.top_role <= target.top_role:
        return "The target must have a lower role than the bot."
    if target.timed_out_until and target.timed_out_until > discord.utils.utcnow():
        return "That member is already timed out. No change made."
    return None


class Community(commands.GroupCog, group_name="community", group_description="Utilities and small games"):
    description = "Independent community tools; no external service or storage."

    @app_commands.command(name="roll", description="Roll one or more dice.")
    async def roll(self, interaction: discord.Interaction, count: app_commands.Range[int, 1, 10] = 1,
                   sides: app_commands.Range[int, 2, 100] = 6):
        total, values = dice_total(count, sides)
        await interaction.response.send_message(
            f"🎲 {count}d{sides}: {', '.join(map(str, values))}\n**Total: {total}**",
            allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="coin", description="Flip a fair coin.")
    async def coin(self, interaction: discord.Interaction):
        await interaction.response.send_message("🪙 " + ("Heads" if randbelow(2) == 0 else "Tails"),
                                                allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="choose", description="Randomly pick one of up to ten choices.")
    @app_commands.describe(options="Separate choices with | (example: tea | coffee | water)")
    async def choose(self, interaction: discord.Interaction, options: str):
        try:
            value = choose_option(options)
        except ValueError as error:
            return await interaction.response.send_message(str(error), ephemeral=True)
        value = discord.utils.escape_mentions(discord.utils.escape_markdown(value))
        await interaction.response.send_message(
            "🎯 " + value, ephemeral=True, suppress_embeds=True,
            allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="server", description="View basic information about this server.")
    async def server(self, interaction: discord.Interaction):
        guild = interaction.guild
        if guild is None:
            return await interaction.response.send_message("Use this in a server.", ephemeral=True)
        name = discord.utils.escape_markdown(guild.name)
        count = guild.member_count if guild.member_count is not None else "Unavailable"
        await interaction.response.send_message(
            f"**{name}**\nCreated: <t:{int(guild.created_at.timestamp())}:D>\nMembers: {count}",
            ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="timestamp", description="Convert a date/time and optional UTC offset into a Discord timestamp.")
    @app_commands.describe(utc="Date and time (YYYY-MM-DD HH:MM); UTC unless offset is supplied",
                           utc_offset="Local UTC offset, e.g. +05:30 or -04:00 (default +00:00)")
    async def timestamp(self, interaction: discord.Interaction, utc: str, utc_offset: str = "+00:00"):
        try:
            epoch = timestamp_epoch(utc, utc_offset)
        except ValueError:
            return await interaction.response.send_message(
                "Use a valid YYYY-MM-DD HH:MM (1970–2099) and UTC offset like +05:30 or -04:00.",
                ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
        await interaction.response.send_message(
            f"<t:{epoch}:F>\n<t:{epoch}:R>\nCopy: `<t:{epoch}:F>` or `<t:{epoch}:R>`",
            ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


    @app_commands.command(name="calc", description="Calculate a bounded arithmetic expression privately.")
    @app_commands.describe(expression="Numbers, + - * / and parentheses (example: (24 + 6) / 3)")
    async def calc(self, interaction: discord.Interaction, expression: str):
        try:
            result = calculate_expression(expression)
        except ValueError as error:
            return await interaction.response.send_message(
                str(error), ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
        await interaction.response.send_message(
            f"Result: `{result}`", ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


class CommunityModeration(commands.GroupCog, group_name="communitymod", group_description="Server moderation"):
    description = "Permission-checked moderation; no automatic actions."

    @app_commands.command(name="timeout", description="Temporarily restrict a server member for up to 60 minutes.")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    async def timeout(self, interaction: discord.Interaction, member: discord.Member,
                      minutes: app_commands.Range[int, 1, 60]):
        guild = interaction.guild
        if guild is None:
            return await interaction.response.send_message("Use this in a server.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            fetched_roles = await guild.fetch_roles()
            cached_roles = {r.id: (r.position, r.permissions.value) for r in guild.roles}
            fresh_roles = {r.id: (r.position, r.permissions.value) for r in fetched_roles}
            if fresh_roles != cached_roles:
                return await interaction.edit_original_response(content="Role information changed. Try again after the server updates.")
            actor = await guild.fetch_member(interaction.user.id)
            target = await guild.fetch_member(member.id)
            bot_member = await guild.fetch_member(interaction.client.user.id)
        except (discord.HTTPException, AttributeError):
            return await interaction.edit_original_response(content="Could not verify member permissions. No change made.")
        denial = timeout_denial(guild, actor, target, bot_member, minutes)
        if denial:
            return await interaction.edit_original_response(content=denial)
        try:
            await target.timeout(timedelta(minutes=minutes), reason="Community moderation: manual timeout")
        except discord.Forbidden:
            return await interaction.edit_original_response(content="Discord denied the timeout.")
        except discord.HTTPException:
            return await interaction.edit_original_response(content="Timeout was not confirmed. Verify the member before retrying.")
        await interaction.edit_original_response(content=f"Timeout applied for {minutes} minute(s).")


async def setup(bot: commands.Bot):
    await bot.add_cog(Community())
    await bot.add_cog(CommunityModeration())
