# Cheemski Community Edition

Self-hosted community bot derived from the MIT-licensed [Vocard](https://github.com/ChocoMeow/Vocard) project at upstream revision 9447b0a41075f53959ad0022d64808abc78732b3. Original copyright notices are retained; see LICENSE. Installed dependencies have their own licenses.

## Features
Music commands, queues, playlists, effects, settings and translations. Includes duplicate-safe queue movement and removal. This public edition does not contain the hosted Cheemski service's AI/personality, economy, leveling, owner-only functionality, dashboard, relay, user data or production infrastructure. No hosted account, credentials or private configuration are included.

## Self-hosting
Use Python 3.12+, a Discord application you own, MongoDB and Lavalink v4. Install requirements in a virtual environment, copy `settings Example.json` to private `settings.json`, fill in your token, application ID, MongoDB and Lavalink configuration (including the node password), then run `python check_setup.py` to check required fields without contacting Discord, MongoDB or Lavalink. If it passes, run `python main.py`. Enable Message Content Intent in your own Discord application if using the default prefix commands. For environment-only configuration, use `client_id: 0` or omit that key, and set `CLIENT_ID` in the project-local `.env` or environment; an empty string is invalid. Existing exported variables override `.env` values. Passing preflight does not verify credentials, connectivity or server permissions. Dashboard IPC and lyrics are disabled by default; optional LRCLIB lyrics may be enabled if appropriate. Use media you have rights to play. Keep your settings, logs and databases out of Git.

Playlist import accepts a Community Edition text export (or a raw single line of encoded track IDs), preserves track order and duplicates, and checks the configured track limit and encoded metadata before creating a playlist. Imports are limited to 4 MiB; malformed files and streams are rejected without adding tracks. It validates metadata offline, not source availability or playback rights.

In a configured song-request channel, explicit prefix commands are handled normally and remain visible; plain text and attachments are routed to the music request handler only once. Request cleanup is best-effort, so missing Manage Messages permission does not block command routing.

## Validation
Run `python -m unittest discover -s tests`. Tests are offline only; production voice playback, Discord authentication and database connectivity must be tested in your own sandbox.

## Community tools
This independently implemented English-only set requires no additional database, service or telemetry.
- `/community roll`: 1–10 dice, 2–100 sides
- `/community coin`: fair coin flip
- `/community choose`: privately pick a random option from 2–10 distinct choices separated by `|`, without pings or link previews
- `/community calc`: privately calculate exact arithmetic with decimals, +, -, *, / and parentheses; bounded input and intermediate results, never executes code
- `/community server`: private basic information about the current server
- `/community timestamp`: convert date/time into copyable Discord timestamps; optional explicit UTC offset (for India, `+05:30`), defaults to UTC. Use the offset in effect on the requested date.
- `/communitymod timeout`: manual 1–60-minute timeout, only where both caller and bot have Moderate Members and the target is below their roles. Existing timeouts are not overwritten. Test in a private sandbox before enabling in a community.
