"""Network-free actual play autocomplete callback and Discord choice serialization."""
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, patch
import discord

async def check_play_autocomplete():
    from cogs import basic as b
    i=N(user=N(id=1))
    cb=b.Basic.play_autocomplete
    def track(uri,title="Fixture"):
        return N(uri=uri,title=title,author="Synthetic",formatted_length="00:01")
    prefix="https://example.invalid/"
    bad=[None,"",123,prefix+"x"*101]
    good=[(prefix+str(n)) for n in range(28)]
    exact100=prefix+"x"*(100-len(prefix))
    tracks=[track(v) for v in bad]+[track(exact100,"x"*130)]+[track(v) for v in good]
    node=N(get_tracks=AsyncMock(return_value=tracks))
    with patch.object(b.voicelink.NodePool,"get_node",return_value=node) as get_node:
        choices=await cb(None,i,"fixture")
        assert len(choices)==25
        assert [x.value for x in choices]==[exact100]+good[:24]
        assert all(isinstance(x,discord.app_commands.Choice) and 1<=len(x.to_dict()["name"])<=100 and 1<=len(x.to_dict()["value"])<=100 for x in choices)
        node.get_tracks.assert_awaited_once_with("fixture",requester=i.user)
        playlist=object.__new__(b.voicelink.Playlist)
        playlist.tracks=tracks
        node.get_tracks.return_value=playlist
        assert [x.value for x in await cb(None,i,"fixture")]==[exact100]+good[:24]
        node.get_tracks.return_value=[track(v) for v in bad]
        assert await cb(None,i,"fixture")==[]
        node.get_tracks.return_value=[]
        assert await cb(None,i,"fixture")==[]
        get_node.reset_mock()
        assert await cb(None,i,prefix+"already-supplied")==[]
        get_node.assert_not_called()
    with patch.object(b.voicelink.NodePool,"get_node",return_value=None):
        assert await cb(None,i,"fixture")==[]
    # History keeps existing newest-first dedup rules and URI bound.
    def encoded(uri,n):
        return b.voicelink.Track.encode({"title":"Fixture","author":"Synthetic","length":1000,
                                 "identifier":str(n),"isStream":False,"uri":uri,"sourceName":"fixture",
                                 "position":0,"artworkUrl":None,"isrc":None})
    data=[encoded(v,n) for n,v in enumerate(good)]+[encoded(prefix+"x"*101,100),encoded(None,101),encoded(good[-1],27)]
    with patch.object(b.MongoDBHandler,"get_user",new=AsyncMock(return_value=data)) as lookup:
        choices=await cb(None,i,"")
        lookup.assert_awaited_once_with(1,d_type="history")
        assert len(choices)==25
        assert [x.value for x in choices]==list(reversed(good))[:25]
        assert all(1<=len(x.to_dict()["value"])<=100 for x in choices)
    print("Actual /play autocomplete: 25 cap, invalid/long URI skipped, 100-char exact preserved, playlist/direct/history/no-node paths.")
