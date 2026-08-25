import io
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.browser import DouyinWebBot
from app.store import account_profile_dir, get_accounts, get_config


def main():
    accounts = [a for a in get_accounts() if a.get("enabled", True)]
    if not accounts:
        print("RESULT: 没有启用的账号，请先在面板中添加并启用")
        return
    acc = accounts[0]
    friends = [f for f in acc.get("friends", []) if f.get("enabled", True)]
    if not friends:
        print("RESULT: 账号[%s] 没有启用的好友，请先添加" % acc.get("name"))
        return
    name = friends[0]["name"]
    print("ACCOUNT:", acc.get("name"))
    print("TARGET:", name)
    bot = DouyinWebBot(get_config(), profile_dir=account_profile_dir(acc))
    bot.start()
    try:
        print("[1] 登录态:", "OK" if bot.is_logged_in() else "未登录")
        ok = bot.goto_message_page()
        print("[2] 消息页路径:", "OK" if ok else "失败", "| URL:", bot.page.url)
        opened = False
        if ok:
            item = bot._find_conv_by_name(name)
            print("[3] 会话列表匹配:", "OK" if item else "未找到")
            if item is None:
                item = bot._open_via_search(name)
                print("[3b] 消息页内搜索:", "OK" if item else "未找到")
            if item is not None:
                item.click()
                time.sleep(2.5)
                opened = bot._has_editor()
                print("[4] 聊天输入框:", "OK" if opened else "未找到", "| URL:", bot.page.url)
        if not opened:
            print(">> 消息页路径未走通，转测主页路径")
            ok2, detail = bot._open_chat_via_profile(name)
            print("[5] 主页路径:", "OK" if ok2 else "失败", "|", detail, "| URL:", bot.page.url)
            opened = ok2
        bot.shot("diagnose_result")
        print("RESULT:", "聊天窗口可打开，可以正常发送" if opened else "两条路径均未走通，请把以上输出发给开发者")
        print("NOTE: 全程未发送任何消息，截图已存 data/shots/")
    finally:
        bot.stop()


if __name__ == "__main__":
    main()
