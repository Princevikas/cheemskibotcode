"""Local, offline preflight for the public Community Edition."""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def problems(settings, env):
    """Return fixed, non-sensitive diagnostics. Never include configuration values."""
    if not isinstance(settings, dict):
        return ["settings.json must contain a JSON object."]
    errors = []
    def value(key, env_key):
        return settings.get(key) or env.get(env_key)
    token = value("token", "TOKEN")
    if not isinstance(token, str) or not token.strip() or token == "YOUR_BOT_TOKEN":
        errors.append("Set the bot token in settings.json or TOKEN.")
    try:
        # Runtime converts the settings value first, then falls back when it is zero.
        raw_id = settings.get("client_id", 0)
        if isinstance(raw_id, bool) or not isinstance(raw_id, (str, int)):
            raise ValueError
        parsed_id = int(raw_id)
        if parsed_id == 0:
            fallback = env.get("CLIENT_ID", "0")
            if isinstance(fallback, bool) or not isinstance(fallback, (str, int)):
                raise ValueError
            parsed_id = int(fallback)
        if parsed_id <= 0:
            raise ValueError
    except (ValueError, TypeError):
        errors.append("Set a positive client_id, or use 0/omit it with CLIENT_ID. Blank client_id is invalid.")
    url = value("mongodb_url", "MONGODB_URL")
    if not isinstance(url, str) or not url.startswith(("mongodb://", "mongodb+srv://")):
        errors.append("Set mongodb_url or MONGODB_URL to a MongoDB URI.")
    name = value("mongodb_name", "MONGODB_NAME")
    if not isinstance(name, str) or not name.strip() or name == "YOUR_MONGODB_DB_NAME":
        errors.append("Set mongodb_name or MONGODB_NAME.")
    nodes = settings.get("nodes")
    if not isinstance(nodes, dict) or not nodes:
        errors.append("Configure at least one Lavalink node for music.")
    else:
        for node in nodes.values():
            if not isinstance(node, dict):
                errors.append("Each Lavalink node must be a JSON object.")
                continue
            if not isinstance(node.get("host"), str) or not node["host"].strip():
                errors.append("A Lavalink node is missing its host.")
            port = node.get("port")
            if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
                errors.append("A Lavalink node has an invalid port; use 1–65535.")
            password = node.get("password")
            if not isinstance(password, str) or not password or password == "CHANGE_ME":
                errors.append("A Lavalink node is missing its configured password.")
    return errors


def load_environment(root):
    """Match dotenv override=False; read only the project-local .env."""
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=root / ".env", override=False)
    return os.environ


def main():
    try:
        settings = json.loads((ROOT / "settings.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        print("Copy settings Example.json to settings.json first.", file=sys.stderr)
        return 1
    except (OSError, UnicodeError, json.JSONDecodeError):
        print("Could not read settings.json as valid JSON. No settings values are shown.", file=sys.stderr)
        return 1
    # Match the application's environment/.env precedence without printing values.
    env = load_environment(ROOT)
    errors = problems(settings, env)
    if errors:
        for message in dict.fromkeys(errors):
            print(message, file=sys.stderr)
        return 1
    print("Local configuration checks passed. No external services were contacted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
