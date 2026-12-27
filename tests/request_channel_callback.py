"""Offline smoke tests of the actual on_message callback, with no Discord login."""
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, Mock, patch
import discord

async def check_request_channel(app):
    settings={"music_request_channel":{"text_channel_id":42}}
    async def run(content="",prefix=None,attachments=(),channel=42,delete_error=None,play_error=None,play_available=True,bot=False,guild=True):
        play=AsyncMock(side_effect=play_error)
        ctx=N(prefix=prefix)
        caller=N(user=N(mention="<@1>"),get_context=AsyncMock(return_value=ctx),
                 get_command=Mock(return_value=play if play_available else None),process_commands=AsyncMock())
        msg=N(author=N(bot=bot),guild=N(id=7) if guild else None,channel=N(id=channel),content=content,
              attachments=list(attachments),delete=AsyncMock(side_effect=delete_error),mention_everyone=False)
        with patch.object(app.MongoDBHandler,"get_settings",new=AsyncMock(return_value=settings)), \
             patch.object(app,"dispatch_message",new=AsyncMock()) as reply:
            await app.Vocard.on_message(caller,msg)
            return caller,msg,play,reply

    # Old callback deleted explicit prefix commands first; Forbidden prevented dispatch.
    forbidden=discord.Forbidden(N(status=403,reason="Forbidden"),"fixture")
    bot,msg,play,reply=await run("!help",prefix="!",delete_error=forbidden)
    msg.delete.assert_not_awaited();play.assert_not_awaited()
    bot.process_commands.assert_awaited_once_with(msg);reply.assert_not_awaited()
    # Unknown prefixed commands also follow ordinary command handling.
    bot,msg,play,reply=await run("!not-a-command",prefix="!")
    msg.delete.assert_not_awaited();play.assert_not_awaited();bot.process_commands.assert_awaited_once_with(msg)
    # Ordinary requests use play exactly once, not a second prefix dispatch.
    bot,msg,play,reply=await run("synthetic search",delete_error=forbidden)
    play.assert_awaited_once_with(bot.get_context.return_value,query="synthetic search")
    msg.delete.assert_awaited_once();bot.process_commands.assert_not_awaited()
    absent=discord.NotFound(N(status=404,reason="Not Found"),"fixture")
    bot,msg,play,reply=await run(attachments=[N(url="https://example.invalid/a"),N(url="https://example.invalid/b")],delete_error=absent)
    assert [call.kwargs["query"] for call in play.await_args_list]==["https://example.invalid/a","https://example.invalid/b"]
    msg.delete.assert_awaited_once();bot.process_commands.assert_not_awaited()
    # Plain message with disabled prefix is still a music request.
    bot,msg,play,reply=await run("synthetic search",prefix="")
    play.assert_awaited_once();bot.process_commands.assert_not_awaited()
    # Empty or other-channel messages are not consumed/deleted.
    for kw in ({"content":""},{"content":"!help","channel":41,"prefix":"!"}):
        bot,msg,play,reply=await run(**kw)
        msg.delete.assert_not_awaited();play.assert_not_awaited();bot.process_commands.assert_awaited_once_with(msg)
    # Missing cog is handled without erasing the user's request.
    bot,msg,play,reply=await run("synthetic search",play_available=False)
    msg.delete.assert_not_awaited();play.assert_not_awaited();bot.process_commands.assert_not_awaited()
    reply.assert_awaited_once()
    # Existing play-error reply preserved, cleanup cannot obscure it.
    bot,msg,play,reply=await run("synthetic search",play_error=ValueError("fixture"),delete_error=forbidden)
    play.assert_awaited_once();reply.assert_awaited_once();msg.delete.assert_awaited_once();bot.process_commands.assert_not_awaited()
    for kw in ({"bot":True},{"guild":False}):
        bot,msg,play,reply=await run("ignored",**kw)
        bot.get_context.assert_not_awaited();bot.process_commands.assert_not_awaited();msg.delete.assert_not_awaited()
    print("Actual offline request-channel callback: prefix preserved, one play dispatch, absent permission/deletion and missing cog safe.")
