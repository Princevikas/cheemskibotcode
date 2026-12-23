"""MIT License

Copyright (c) 2023 - present Vocard Development

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

import aiohttp
from abc import ABC, abstractmethod
from typing import Optional, Type

class LyricsPlatform(ABC):
    @abstractmethod
    async def get_lyrics(self, title: str, artist: str) -> Optional[dict[str, str]]:
        ...

class Lrclib(LyricsPlatform):
    def __init__(self):
        self.base_url: str = "https://lrclib.net/api/"

    async def get(self, url, params: dict = None) -> list[dict]:
        try:
            async with aiohttp.ClientSession() as session:
                resp = await session.get(url=url, headers={"User-Agent": "CheemskiCommunity/0.1"}, params=params)
                if resp.status != 200:
                    return None
                return await resp.json()
        except:
            return []
        
    async def get_lyrics(self, title: str, artist: str) -> Optional[dict[str, str]]:
        params = {"q": title}
        result = await self.get(self.base_url + "search", params)
        if result:
            return {"default": result[0].get("plainLyrics", "")}

LYRICS_PLATFORMS: dict[str, Type[LyricsPlatform]] = {"lrclib": Lrclib}
