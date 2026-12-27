"""Bounded offline parsing of Community Edition playlist exports."""
from base64 import b64decode
from binascii import Error as Base64Error

MAX_IMPORT_BYTES = 4 * 1024 * 1024
MAX_TRACK_ID_LENGTH = 16 * 1024
RAW_MARKER = "----------->Raw Info<-----------"


class InvalidPlaylist(ValueError):
    pass


class TooManyTracks(InvalidPlaylist):
    pass


class StreamTrack(InvalidPlaylist):
    pass


def parse_playlist_import(data, max_tracks, decode_track):
    """Return only validated encoded track IDs, preserving order and duplicates.

    Accept the existing text export (including trailing newline/CRLF/BOM) and
    a legacy raw single line. No downloads, player calls or DB writes.
    """
    if (type(data) is not bytes or not 0 < len(data) <= MAX_IMPORT_BYTES
            or type(max_tracks) is not int or max_tracks < 1):
        raise InvalidPlaylist("Invalid playlist file or limit.")
    try:
        lines = data.decode("utf-8-sig").splitlines()
    except UnicodeError:
        raise InvalidPlaylist("Invalid playlist encoding.") from None
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines or (len(lines) > 1 and lines[-2] != RAW_MARKER):
        raise InvalidPlaylist("Missing playlist export data.")
    # Count before splitting/decoding; the attachment size independently
    # bounds memory even with an unusually large configured track limit.
    raw = lines[-1]
    if raw.count(",") + 1 > max_tracks:
        raise TooManyTracks("Playlist track limit exceeded.")
    tracks = [part.strip() for part in raw.split(",")]
    for track in tracks:
        if not 1 <= len(track) <= MAX_TRACK_ID_LENGTH:
            raise InvalidPlaylist("Invalid encoded track.")
        try:
            blob = b64decode(track, validate=True)
            if len(blob) < 5:
                raise InvalidPlaylist("Invalid encoded track.")
            header = int.from_bytes(blob[:4], "big")
            flags = header >> 30
            if flags not in (0, 1) or (header & 0x3fffffff) != len(blob) - 4:
                raise InvalidPlaylist("Invalid track header.")
            if flags == 1 and blob[4] not in (1, 2, 3):
                raise InvalidPlaylist("Unsupported encoded track version.")
            info = decode_track(track)
        except (Base64Error, ValueError, TypeError, IndexError, OverflowError, OSError):
            raise InvalidPlaylist("Invalid encoded track.") from None
        except Exception:
            # Existing decoder can raise struct.error or Unicode errors on
            # truncated data. Never expose attachment content in a response.
            raise InvalidPlaylist("Invalid encoded track.") from None
        if not isinstance(info, dict) or type(info.get("isStream")) is not bool:
            raise InvalidPlaylist("Invalid track metadata.")
        if info["isStream"]:
            raise StreamTrack("Streaming tracks are not allowed.")
    return tracks
