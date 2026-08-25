import random
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler

from .logger import get_logger
from .store import get_config


class SparkScheduler:
    def __init__(self, job):
        self.job = job
        self.log = get_logger()
        self.sched = BackgroundScheduler(daemon=True)

    def start(self):
        self.sched.add_job(self.rearm, "cron", hour=0, minute=2, id="rearm")
        self.sched.start()
        self.rearm()

    def rearm(self):
        try:
            self.sched.remove_job("daily_run")
        except Exception:
            pass
        sch = get_config()["schedule"]
        if not sch.get("enabled"):
            self.log.info("每日定时已关闭")
            return
        now = datetime.now()
        start_h = max(0, min(int(sch["start_hour"]), 23))
        end_h = max(start_h + 1, min(int(sch["end_hour"]), 24))
        earliest = now + timedelta(minutes=2)
        for offset in (0, 1):
            base = now + timedelta(days=offset)
            lo = base.replace(hour=start_h, minute=0, second=0, microsecond=0)
            hi = base.replace(hour=end_h - 1, minute=45, second=0, microsecond=0)
            eff_lo = max(lo, earliest)
            span = int((hi - eff_lo).total_seconds())
            if span <= 60:
                continue
            margin = int(span * 0.05)
            run_at = eff_lo + timedelta(seconds=random.randint(margin, span - margin))
            self.sched.add_job(self.job, "date", run_date=run_at, id="daily_run")
            self.log.info(
                "下一次自动续火花时间：%s（窗口 %02d:00-%02d:45）",
                run_at.strftime("%Y-%m-%d %H:%M"),
                start_h,
                end_h,
            )
            return
        self.log.warning("未找到有效的执行窗口，请检查定时设置")

    def next_run(self):
        job = self.sched.get_job("daily_run") if getattr(self, "sched", None) else None
        if job is None:
            return None
        return getattr(job.trigger, "run_date", None)
