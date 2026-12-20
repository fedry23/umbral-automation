"""Neither MP4 container duration nor the presence of two tracks proves coverage."""
import math


def require_tracks(video, audio, expected):
    for track in (video, audio):
        try:
            measured = float(track["duration"])
            origin = float(track.get("start_time", 0))
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError("Duración de pista ausente") from exc
        if (not all(math.isfinite(n) for n in (origin, measured, expected))
                or measured <= 0 or abs(measured-expected) > .3 or abs(origin) > .2
                or abs(origin+measured-expected) > .3):
            raise ValueError("Pista incompleta o desincronizada")
