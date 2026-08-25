import random
import time


def sleep_between(min_s, max_s):
    time.sleep(random.uniform(min_s, max_s))


def ms_jitter(min_ms, max_ms):
    return random.randint(max(1, int(min_ms)), max(1, int(max_ms)))


def pick_message(templates, name):
    tpl = random.choice(templates) if templates else "在吗？"
    return tpl.replace("{昵称}", name)


def random_run_seconds(start_hour, end_hour):
    lo = int(start_hour) * 3600
    hi = int(end_hour) * 3600
    if hi <= lo + 600:
        hi = lo + 3600
    margin = int((hi - lo) * 0.05)
    return random.randint(lo + margin, hi - margin)


def seconds_until_today(h, m=0):
    import datetime

    now = datetime.datetime.now()
    target = now.replace(hour=h, minute=m, second=0, microsecond=0)
    return (target - now).total_seconds()
