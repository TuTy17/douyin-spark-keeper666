import threading
from datetime import date, datetime

from . import store
from .browser import DouyinWebBot
from .humanize import pick_message, sleep_between
from .logger import get_logger

state_lock = threading.RLock()
stop_event = threading.Event()

status = {
    "running": False,
    "phase": "",
    "current_account": "",
    "account_index": 0,
    "account_total": 0,
    "current_friend": "",
    "index": 0,
    "total": 0,
    "started_at": "",
    "finished_at": "",
    "results": [],
    "login_pending": False,
    "login_message": "",
}


def snapshot():
    with state_lock:
        return dict(status)


def _update(**kw):
    with state_lock:
        status.update(kw)


def run_once(force=False, only_pending=True):
    with state_lock:
        if status["running"] or status["login_pending"]:
            return False, "已有任务或登录流程在运行，请稍后再试"
        status["running"] = True
    t = threading.Thread(target=_run_worker, args=(force, only_pending), daemon=True)
    t.start()
    return True, "任务已启动"


def _run_worker(force, only_pending):
    log = get_logger()
    stop_event.clear()
    cfg = store.get_config()
    today = date.today().isoformat()
    try:
        accounts = [a for a in store.get_accounts() if a.get("enabled", True)]
        work = []
        for acc in accounts:
            frs = [f for f in acc.get("friends", []) if f.get("enabled", True)]
            if not force and only_pending:
                frs = [f for f in frs if f.get("last_sent") != today]
            if frs:
                work.append((acc, frs))
        _update(
            phase="准备中",
            current_account="",
            current_friend="",
            account_index=0,
            account_total=len(work),
            index=0,
            total=0,
            results=[],
            started_at=datetime.now().isoformat(timespec="seconds"),
            finished_at="",
        )
        if not work:
            log.info("今天没有需要续火花的好友")
            _update(phase="完成：今天没有待处理的好友")
            return
        b = cfg["behavior"]
        all_accounts = store.get_accounts()
        results = []
        acc_status = ""
        for ai, (acc, frs) in enumerate(work, 1):
            if stop_event.is_set():
                break
            acc_name = acc.get("name") or ("账号%s" % acc.get("id"))
            _update(
                current_account=acc_name,
                account_index=ai,
                total=len(frs),
                index=0,
                phase="发送中",
            )
            log.info("=== 账号[%s] 开始处理 %d 位好友 ===", acc_name, len(frs))
            bot = DouyinWebBot(cfg, profile_dir=store.account_profile_dir(acc))
            try:
                bot.start()
                if not bot.is_logged_in():
                    _update(
                        login_pending=True,
                        login_message="账号[%s] 请在打开的浏览器中扫码登录" % acc_name,
                    )
                    logged = bot.login_interactive()
                    _update(login_pending=False, login_message="")
                    if not logged:
                        raise RuntimeError("登录超时，跳过该账号")
                for i, fr in enumerate(frs, 1):
                    if stop_event.is_set():
                        break
                    name = fr.get("name", "")
                    _update(current_friend=name, index=i)
                    msg = pick_message(cfg.get("messages", []), name)
                    ok, detail = bot.send_to(name, msg)
                    results.append(
                        {"account": acc_name, "name": name, "ok": ok, "detail": detail}
                    )
                    _update(results=list(results))
                    for a in all_accounts:
                        if a.get("id") != acc.get("id"):
                            continue
                        for rec in a.get("friends", []):
                            if rec.get("id") == fr.get("id"):
                                rec["last_status"] = ("成功" if ok else detail)[:40]
                                if ok:
                                    rec["last_sent"] = today
                    store.save_accounts(all_accounts)
                    if ok:
                        log.info("[%s %d/%d] %s 续火花成功：%s", acc_name, i, len(frs), name, msg)
                    else:
                        log.warning("[%s %d/%d] %s 发送失败：%s", acc_name, i, len(frs), name, detail)
                    if i < len(frs) and not stop_event.is_set():
                        sleep_between(b["min_gap_seconds"], b["max_gap_seconds"])
                acc_status = "已停止" if stop_event.is_set() else "成功"
            except Exception as e:
                log.error("账号[%s] 异常：%s", acc_name, e)
                acc_status = ("异常：" + str(e))[:40]
            finally:
                try:
                    bot.stop()
                except Exception:
                    pass
            for a in all_accounts:
                if a.get("id") == acc.get("id"):
                    a["last_run"] = today
                    a["last_status"] = acc_status
            store.save_accounts(all_accounts)
            if ai < len(work) and not stop_event.is_set():
                log.info("切换下一个账号，随机等待中…")
                sleep_between(b["min_gap_seconds"], b["max_gap_seconds"])
        final_phase = "已完成" if not stop_event.is_set() else "已停止"
        _update(phase=final_phase, current_friend="", current_account="")
        log.info("本轮结束：%s", final_phase)
    except Exception as e:
        log.error("本轮执行异常：%s", e)
        _update(phase="异常：" + str(e)[:80])
    finally:
        _update(running=False, finished_at=datetime.now().isoformat(timespec="seconds"))


def request_stop():
    stop_event.set()
    return "已请求停止，将在当前好友处理完后退出"


def start_login(account_id):
    with state_lock:
        if status["running"]:
            return False, "任务运行中，请稍后再试"
        if status["login_pending"]:
            return False, "登录流程进行中"
        acc = None
        for a in store.get_accounts():
            if a.get("id") == account_id:
                acc = a
                break
        if acc is None:
            return False, "账号不存在"
        status["login_pending"] = True
        status["login_message"] = "正在打开浏览器…"

    def worker():
        log = get_logger()
        bot = DouyinWebBot(store.get_config(), profile_dir=store.account_profile_dir(acc))
        try:
            bot.start()
            ok = bot.login_interactive(timeout=300)
            msg = "登录成功" if ok else "登录超时，请重试"
            log.info("账号[%s] 扫码登录结果：%s", acc.get("name"), msg)
            _update(login_message=msg)
        except Exception as e:
            _update(login_message="登录异常：" + str(e)[:80])
        finally:
            try:
                bot.stop()
            except Exception:
                pass
            _update(login_pending=False)

    threading.Thread(target=worker, daemon=True).start()
    return True, "浏览器已打开，请使用该账号的抖音 APP 扫码"
