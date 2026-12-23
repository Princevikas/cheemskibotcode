# Contributing

1. Fork the public repository and create a branch.
2. Use Python 3.12 in an isolated virtual environment and install `requirements.txt`.
3. Run `python -m unittest discover -s tests -v` and `python tests/offline_smoke.py`.
4. Submit a pull request with a description and tests. CI runs offline tests and imports; no live Discord, MongoDB or Lavalink connection is made.

For a local bot, use a separate test Discord application and test server, with the minimum permissions required for the features you enable. Copy the example settings into ignored `settings.json` locally. Never commit real tokens, API keys, database credentials, member records, private URLs, or runtime logs. Do not post secrets in public issue reports. If a credential is exposed, revoke and replace it immediately.

Keep changes scoped to this public edition and preserve MIT notices. Do not copy hosted/private service modules or assets without verified rights and review.
