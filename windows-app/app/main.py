from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse

from . import keeper, store
from .logger import get_logger, tail_lines
from .scheduler import SparkScheduler

BASE = Path(__file__).resolve().parent.parent
WEB = BASE / "web" / "index.html"

app = FastAPI(title="SparkKeeper")
sched = None


@app.on_event("startup")
def _startup():
    store.ensure_dirs()
    get_logger()
    global sched
    sched = SparkScheduler(lambda: keeper.run_once(force=False, only_pending=True))
    sched.start()


@app.on_event("shutdown")
def _shutdown():
    if sched:
        try:
            sched.sched.shutdown(wait=False)
        except Exception:
            pass


@app.get("/")
def index():
    return FileResponse(WEB)


@app.get("/api/state")
def api_state():
    nr = sched.next_run() if sched else None
    return {
        "accounts": store.get_accounts(),
        "config": store.get_config(),
        "run": keeper.snapshot(),
        "next_run": nr.isoformat(timespec="seconds") if nr else None,
    }


@app.post("/api/config")
def api_set_config(payload: dict):
    saved = store.save_config(payload)
    if sched:
        sched.rearm()
    return {"ok": True, "config": saved}


@app.post("/api/accounts")
def api_add_account(payload: dict):
    accs = store.get_accounts()
    name = (payload.get("name") or "").strip() or ("账号%d" % (len(accs) + 1))
    nid = max([a.get("id", 0) for a in accs], default=0) + 1
    accs.append(
        {
            "id": nid,
            "name": name,
            "profile": "profiles/account_%d" % nid,
            "enabled": True,
            "last_run": "",
            "last_status": "",
            "friends": [],
        }
    )
    store.save_accounts(accs)
    return {"ok": True, "msg": "已添加，请对该账号扫码登录", "accounts": accs}


@app.put("/api/accounts/{aid}")
def api_update_account(aid: int, payload: dict):
    accs = store.get_accounts()
    for a in accs:
        if a.get("id") == aid:
            for k in ("name", "enabled"):
                if k in payload:
                    a[k] = payload[k]
            store.save_accounts(accs)
            return {"ok": True, "accounts": accs}
    return {"ok": False, "msg": "未找到该账号"}


@app.delete("/api/accounts/{aid}")
def api_delete_account(aid: int):
    accs = store.get_accounts()
    if len(accs) <= 1:
        return {"ok": False, "msg": "至少保留一个账号"}
    accs = [a for a in accs if a.get("id") != aid]
    store.save_accounts(accs)
    return {"ok": True, "msg": "已删除（登录文件保留，可随时重建同名账号）", "accounts": accs}


@app.post("/api/accounts/{aid}/friends")
def api_add_friend(aid: int, payload: dict):
    accs = store.get_accounts()
    for a in accs:
        if a.get("id") != aid:
            continue
        name = (payload.get("name") or "").strip()
        if not name:
            return {"ok": False, "msg": "昵称不能为空"}
        if any(f.get("name") == name for f in a.get("friends", [])):
            return {"ok": False, "msg": "该好友已存在"}
        fid = max([f.get("id", 0) for f in a.get("friends", [])], default=0) + 1
        a.setdefault("friends", []).append(
            {
                "id": fid,
                "name": name,
                "note": payload.get("note", ""),
                "enabled": True,
                "last_sent": "",
                "last_status": "",
            }
        )
        store.save_accounts(accs)
        return {"ok": True, "msg": "已添加", "accounts": accs}
    return {"ok": False, "msg": "未找到该账号"}


@app.put("/api/accounts/{aid}/friends/{fid}")
def api_update_friend(aid: int, fid: int, payload: dict):
    accs = store.get_accounts()
    for a in accs:
        if a.get("id") != aid:
            continue
        for f in a.get("friends", []):
            if f.get("id") == fid:
                for k in ("name", "note", "enabled"):
                    if k in payload:
                        f[k] = payload[k]
                store.save_accounts(accs)
                return {"ok": True, "accounts": accs}
    return {"ok": False, "msg": "未找到该好友"}


@app.delete("/api/accounts/{aid}/friends/{fid}")
def api_delete_friend(aid: int, fid: int):
    accs = store.get_accounts()
    for a in accs:
        if a.get("id") != aid:
            continue
        a["friends"] = [f for f in a.get("friends", []) if f.get("id") != fid]
        store.save_accounts(accs)
        return {"ok": True, "msg": "已删除", "accounts": accs}
    return {"ok": False, "msg": "未找到该账号"}


@app.post("/api/run")
def api_run(payload: dict):
    ok, msg = keeper.run_once(
        force=bool((payload or {}).get("force")),
        only_pending=bool((payload or {}).get("only_pending", True)),
    )
    return {"ok": ok, "msg": msg}


@app.post("/api/stop")
def api_stop():
    return {"ok": True, "msg": keeper.request_stop()}


@app.post("/api/login")
def api_login(payload: dict):
    aid = (payload or {}).get("account_id")
    if aid is None:
        accs = store.get_accounts()
        aid = accs[0]["id"] if accs else None
    ok, msg = keeper.start_login(int(aid))
    return {"ok": ok, "msg": msg}


@app.get("/api/logs")
def api_logs(n: int = 200):
    return {"lines": tail_lines(min(n, 500))}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8517)
