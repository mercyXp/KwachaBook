from datetime import datetime
from zoneinfo import ZoneInfo

LUSAKA = ZoneInfo("Africa/Lusaka")


def now():
    return datetime.now(LUSAKA)


def today():
    return now().date()
