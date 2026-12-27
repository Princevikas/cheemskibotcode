"""Actual command callback, synthetic settings, network forbidden."""
import asyncio
import os
import sys
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, patch
sys.path.insert(0, os.getcwd())

def guard(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        raise RuntimeError("Offline import callback forbids network")
sys.addaudithook(guard)

import discord
import cogs.playlist as p
from cogs.playlist_import import MAX_IMPORT_BYTES, RAW_MARKER


def encoded(stream=False):
    return p.voicelink.Track.encode({"title":"Synthetic", "author":"Fixture", "length":1000,
                                     "identifier":"fixture", "isStream":stream, "uri":None,
                                     "sourceName":"fixture", "position":0, "artworkUrl":None, "isrc":None})


async def main():
    track = encoded()
    cog = p.Playlists(None)
    ctx = N(author=N(id=123), interaction=None, defer=AsyncMock())
    callback = p.Playlists._import.callback
    with patch.object(p.Config, "get_playlist_config", return_value=(5,2,"Favourite")), \
         patch.object(p, "check_playlist", new=AsyncMock(return_value={"200":{"name":"Favourite"}})) as lookup, \
         patch.object(p.MongoDBHandler, "update_user", new=AsyncMock()) as write, \
         patch.object(p, "send_localized_message", new=AsyncMock()) as reply:
        cases = [
            (b"invalid", "playlist.errors.track"),
            (b"\xff", "playlist.errors.track"),
            ((",".join([track]*3)).encode(), "playlist.errors.trackLimitReached"),
            (encoded(True).encode(), "playlist.errors.streamNotAllowed"),
        ]
        for data, message in cases:
            a=N(size=len(data),read=AsyncMock(return_value=data))
            await callback(cog,ctx,"Fixture",a)
            assert reply.await_args.args[1]==message and reply.await_args.kwargs["ephemeral"]
        lookup.assert_not_awaited();write.assert_not_awaited()
        a=N(size=MAX_IMPORT_BYTES+1,read=AsyncMock())
        await callback(cog,ctx,"Fixture",a)
        a.read.assert_not_awaited();lookup.assert_not_awaited();write.assert_not_awaited()
        a=N(size=100,read=AsyncMock(side_effect=discord.HTTPException(N(status=404,reason="Not Found"),"fixture")))
        await callback(cog,ctx,"Fixture",a)
        lookup.assert_not_awaited();write.assert_not_awaited()
        data=("Header\r\n"+RAW_MARKER+"\r\n"+track+","+track+"\r\n").encode()
        a=N(size=len(data),read=AsyncMock(return_value=data))
        ctx.interaction=N(response=N(is_done=lambda:False))
        await callback(cog,ctx,"Fixture",a)
        ctx.defer.assert_awaited_once_with(ephemeral=True)
        write.assert_awaited_once()
        assert write.await_args.args[0]==123
        record=write.await_args.args[1]["$set"]["playlist.201"]
        assert record=={"tracks":[track,track],"perms":{"read":[],"write":[],"remove":[]},"name":"Fixture","type":"playlist"}
        assert reply.await_args.args[1]=="playlist.actions.created"
        write.reset_mock();lookup.return_value={str(i):{"name":f"p{i}"} for i in range(200,210)}
        with patch.object(p.Config,"get_playlist_config",return_value=(20,2,"Favourite")):
            await callback(cog,ctx,"Fixture",a)
        write.assert_not_awaited()
        assert reply.await_args.args[1]=="playlist.errors.limitReached"
    print("Actual offline hybrid import callback: invalid/overlimit/stream/read-error no user lookup/write; valid exactly one insert.")


if __name__=="__main__":asyncio.run(main())
