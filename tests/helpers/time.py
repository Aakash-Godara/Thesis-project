from datetime import datetime, timezone
from zoneinfo import ZoneInfo

def london_str_to_utc_iso(s: str) -> str:
    tz = ZoneInfo("Europe/London")
    try:
        dt = datetime.fromisoformat(s.replace("Z","+00:00"))
    except ValueError:
        dt = datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")