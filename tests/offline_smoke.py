"""CI smoke test: synthetic settings in a temporary copy, never a live login."""
import ast
import asyncio
import importlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def guard_network(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        raise RuntimeError("Offline smoke test forbids network connections")


def main():
    for name in ("cogs", "langs", "local_langs", "voicelink", "tests"):
        for path in (ROOT / name).rglob("*"):
            if path.suffix == ".py":
                ast.parse(path.read_text(encoding="utf-8"))
            elif path.suffix == ".json":
                json.loads(path.read_text(encoding="utf-8"))
    for path in ROOT.glob("*.py"):
        ast.parse(path.read_text(encoding="utf-8"))
    settings = json.loads((ROOT / "settings Example.json").read_text(encoding="utf-8"))
    settings.update(token="TEST_ONLY", client_id=1, mongodb_url="mongodb://127.0.0.1:27017",
                    mongodb_name="test_only", nodes={})
    with tempfile.TemporaryDirectory() as temp:
        target = Path(temp)
        for name in ("cogs", "langs", "local_langs", "voicelink"):
            shutil.copytree(ROOT / name, target / name, ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("main.py", "function.py", "community_version.py"):
            shutil.copyfile(ROOT / name, target / name)
        (target / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
        old_cwd = Path.cwd()
        os.chdir(target)
        sys.path.insert(0, str(target))
        try:
            sys.addaudithook(guard_network)
            app = importlib.import_module("main")
            for name in ("basic", "effect", "listeners", "playlist", "settings", "task", "community"):
                importlib.import_module("cogs." + name)

            async def check():
                from play_autocomplete_callback import check_play_autocomplete
                await check_play_autocomplete()
                async with app.bot:
                    for name in ("basic", "effect", "playlist", "settings", "community"):
                        await app.bot.load_extension("cogs." + name)
                    names = [(cmd.name, getattr(cmd, "type", None)) for cmd in app.bot.tree.get_commands()]
                    assert len(names) == len(set(names))
                    assert ("community", None) in names and ("communitymod", None) in names
                    print(f"Offline registration: {len(names)} distinct top-level commands")
                    from request_channel_callback import check_request_channel
                    await check_request_channel(app)

            asyncio.run(check())
        finally:
            sys.path.pop(0)
            os.chdir(old_cwd)


if __name__ == "__main__":
    main()
