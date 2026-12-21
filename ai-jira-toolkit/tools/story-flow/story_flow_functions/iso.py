import datetime as dt


def iso(ts: dt.datetime) -> str:
    return ts.isoformat().replace("+00:00", "Z")
