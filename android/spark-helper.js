"ui";

/**
 * 火花守护者 · 安卓版（基于 AutoX.js 无障碍服务）
 * 使用方法见同目录《使用说明.md》
 */

ui.layout(
    '<scroll xmlns:android="http://schemas.android.com/apk/res/android">' +
    '  <vertical padding="16" background="#f5f6fa">' +
    '    <horizontal gravity="center" marginBottom="8">' +
    '      <text text="🔥 火花守护者" textSize="22sp" textStyle="bold"/>' +
    '    </horizontal>' +
    '    <text text="好友昵称（每行一个，需与抖音消息列表显示一致）" textSize="13sp" textColor="#666666" marginTop="8"/>' +
    '    <input id="friends" height="130" gravity="top" bg="#ffffff" marginTop="4"/>' +
    '    <text text="消息模板（每行一条，随机发送，支持 {昵称}）" textSize="13sp" textColor="#666666" marginTop="10"/>' +
    '    <input id="templates" height="110" gravity="top" bg="#ffffff" marginTop="4"/>' +
    '    <horizontal margin="0" marginTop="10">' +
    '      <vertical layout_weight="1"><text text="开始小时(0-23)" textSize="13sp" textColor="#666666"/><input id="startHour" inputType="number" bg="#ffffff"/></vertical>' +
    '      <vertical layout_weight="1" marginLeft="8"><text text="结束小时(1-24)" textSize="13sp" textColor="#666666"/><input id="endHour" inputType="number" bg="#ffffff"/></vertical>' +
    '    </horizontal>' +
    '    <horizontal marginTop="10">' +
    '      <vertical layout_weight="1"><text text="好友间隔最小(秒)" textSize="13sp" textColor="#666666"/><input id="minGap" inputType="number" bg="#ffffff"/></vertical>' +
    '      <vertical layout_weight="1" marginLeft="8"><text text="好友间隔最大(秒)" textSize="13sp" textColor="#666666"/><input id="maxGap" inputType="number" bg="#ffffff"/></vertical>' +
    '    </horizontal>' +
    '    <checkbox id="enabled" text="开启每日定时（在时间窗口内随机时刻执行）" marginTop="12"/>' +
    '    <horizontal marginTop="14">' +
    '      <button id="saveBtn" text="保存配置" style="Widget.AppCompat.Button.Colored" layout_weight="1"/>' +
    '      <button id="runBtn" text="立即执行一次" style="Widget.AppCompat.Button.Colored" layout_weight="1" marginLeft="8"/>' +
    '    </horizontal>' +
    '    <text text="运行日志" textSize="13sp" textColor="#666666" marginTop="14"/>' +
    '    <input id="logBox" height="200" gravity="top" bg="#101826" color="#cbd5e1" textSize="11sp" enabled="false" marginTop="4"/>' +
    '    <text text="仅供学习交流与个人社交辅助，请勿用于营销或骚扰，账号风险自担。" textSize="11sp" textColor="#999999" marginTop="10" gravity="center"/>' +
    '  </vertical>' +
    '</scroll>'
);

var storage = storages.create("spark_helper");
var busy = false;
var LOG_LINES = [];

var DEFAULT_CFG = {
    enabled: true,
    friends: [],
    templates: [
        "早呀~ 冒个泡",
        "在吗？来续一下小火苗",
        "今日份火花已送达",
        "记得按时吃饭呀"
    ],
    startHour: 9,
    endHour: 21,
    minGapSec: 45,
    maxGapSec: 180
};

function pad(n) { return n < 10 ? "0" + n : "" + n; }

function loadCfg() {
    var cfg = {};
    for (var k in DEFAULT_CFG) cfg[k] = DEFAULT_CFG[k];
    var raw = storage.get("cfg", null);
    if (raw) {
        try {
            var saved = JSON.parse(raw);
            for (var k2 in saved) cfg[k2] = saved[k2];
        } catch (e) {}
    }
    return cfg;
}

function fillUi() {
    var cfg = loadCfg();
    ui.friends.setText(cfg.friends.join("\n"));
    ui.templates.setText(cfg.templates.join("\n"));
    ui.startHour.setText(String(cfg.startHour));
    ui.endHour.setText(String(cfg.endHour));
    ui.minGap.setText(String(cfg.minGapSec));
    ui.maxGap.setText(String(cfg.maxGapSec));
    ui.enabled.setChecked(cfg.enabled);
}

function cfgFromUi() {
    var cfg = loadCfg();
    var lines = function (s) {
        var arr = String(s).split("\n");
        var out = [];
        for (var i = 0; i < arr.length; i++) {
            var t = arr[i].replace(/^\s+|\s+$/g, "");
            if (t) out.push(t);
        }
        return out;
    };
    var friends = lines(ui.friends.getText());
    var tpls = lines(ui.templates.getText());
    if (friends.length) cfg.friends = friends;
    if (tpls.length) cfg.templates = tpls;
    var num = function (v, d) { var n = parseInt(v); return isNaN(n) ? d : n; };
    cfg.startHour = num(ui.startHour.getText(), cfg.startHour);
    cfg.endHour = num(ui.endHour.getText(), cfg.endHour);
    cfg.minGapSec = num(ui.minGap.getText(), cfg.minGapSec);
    cfg.maxGapSec = Math.max(num(ui.maxGap.getText(), cfg.maxGapSec), cfg.minGapSec + 5);
    cfg.enabled = ui.enabled.isChecked();
    return cfg;
}

function appendLog(s) {
    var d = new Date();
    var stamp = pad(d.getHours()) + ":" + pad(d.getMinutes()) + ":" + pad(d.getSeconds());
    LOG_LINES.push(stamp + "  " + s);
    if (LOG_LINES.length > 200) LOG_LINES.shift();
    try { files.append("/sdcard/火花守护者日志.txt", stamp + "  " + s + "\n"); } catch (e) {}
    ui.run(function () { ui.logBox.setText(LOG_LINES.join("\n")); });
}

function pickMsg(tpls, name) {
    var tpl = tpls.length ? tpls[Math.floor(Math.random() * tpls.length)] : "在吗？";
    return tpl.split("{昵称}").join(name);
}

function getDoneMap(today) {
    var raw = storage.get("done_" + today, null);
    if (!raw) return {};
    try { return JSON.parse(raw); } catch (e) { return {}; }
}

function saveDoneMap(today, map) {
    storage.put("done_" + today, JSON.stringify(map));
}

function formatDate(d) {
    return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
}

function sendToOne(name, msg) {
    home();
    sleep(random(800, 1600));
    launchApp("抖音");
    sleep(random(4500, 7000));

    var tab = text("消息").findOne(8000) || desc("消息").findOne(4000);
    if (!tab) { appendLog(name + ": 未找到「消息」入口"); return false; }
    tab.click();
    sleep(random(1200, 2200));

    var entered = false;
    var item = textContains(name).findOnce();
    if (item) entered = item.click();
    if (!entered) {
        var searchEntry = descContains("搜索").findOne(3000) || idContains("search").findOne(2000);
        if (searchEntry) { searchEntry.click(); sleep(random(800, 1500)); }
        var input = className("android.widget.EditText").findOne(6000);
        if (!input) { appendLog(name + ": 未找到搜索框"); back(); return false; }
        input.setText(name);
        sleep(random(1500, 2600));
        var result = textContains(name).findOne(5000);
        if (!result) { appendLog(name + ": 搜索无结果"); back(); return false; }
        entered = result.click();
    }
    if (!entered) { appendLog(name + ": 无法进入会话"); return false; }
    sleep(random(1200, 2200));

    var editor = className("android.widget.EditText").findOne(8000);
    if (!editor) { appendLog(name + ": 未找到聊天输入框"); back(); return false; }
    editor.click();
    sleep(random(500, 1000));
    editor.setText(msg);
    sleep(random(600, 1200));
    var send = text("发送").findOne(4000) || desc("发送").findOne(2000);
    if (!send) { appendLog(name + ": 未找到发送按钮"); back(); return false; }
    send.click();
    sleep(random(1000, 1800));
    back();
    sleep(random(600, 1000));
    return true;
}

function runAll(manual) {
    if (busy) { appendLog("已有任务在执行，忽略本次请求"); return; }
    busy = true;
    try {
        var cfg = manual ? cfgFromUi() : loadCfg();
        if (!cfg.friends.length) { appendLog("好友列表为空"); return; }
        var today = formatDate(new Date());
        var doneMap = manual ? {} : getDoneMap(today);
        for (var i = 0; i < cfg.friends.length; i++) {
            var name = cfg.friends[i];
            if (!manual && doneMap[name]) { appendLog("跳过（今天已发）：" + name); continue; }
            var msg = pickMsg(cfg.templates, name);
            var ok = false;
            try { ok = sendToOne(name, msg); } catch (e) { appendLog(name + ": 异常 " + e); }
            appendLog((ok ? "✔ 成功 " : "✘ 失败 ") + name + " -> " + msg);
            if (ok) { doneMap[name] = true; saveDoneMap(today, doneMap); }
            if (i < cfg.friends.length - 1) {
                var gap = cfg.minGapSec + Math.random() * Math.max(0, cfg.maxGapSec - cfg.minGapSec);
                sleep(gap * 1000);
            }
        }
        appendLog("本轮执行完毕");
    } finally {
        busy = false;
    }
}

function tick() {
    var cfg = loadCfg();
    if (!cfg.enabled || !cfg.friends.length) return;
    var d = new Date();
    var today = formatDate(d);
    var planKey = "plan_" + today;
    var plan = storage.get(planKey, null);
    if (plan === null) {
        var lo = cfg.startHour * 60;
        var hi = Math.max(cfg.endHour * 60 - 30, lo + 30);
        plan = lo + Math.floor(Math.random() * (hi - lo));
        storage.put(planKey, String(plan));
    }
    var nowMin = d.getHours() * 60 + d.getMinutes();
    if (nowMin >= Number(plan) && storage.get("done_" + today, "") !== "yes") {
        storage.put("done_" + today, "yes");
        threads.start(function () { runAll(false); });
    }
}

if (auto.service == null) {
    toastLog("请先开启无障碍服务：设置 → 无障碍 → AutoX.js");
    app.startActivity({ action: "android.settings.ACCESSIBILITY_SETTINGS" });
} else {
    fillUi();
    ui.saveBtn.on("click", function () {
        var cfg = cfgFromUi();
        storage.put("cfg", JSON.stringify(cfg));
        toast("配置已保存：" + cfg.friends.length + " 位好友");
        appendLog("配置已保存");
    });
    ui.runBtn.on("click", function () {
        var cfg = cfgFromUi();
        storage.put("cfg", JSON.stringify(cfg));
        threads.start(function () { runAll(true); });
    });
    threads.start(function () {
        while (true) {
            try { tick(); } catch (e) { appendLog("调度异常：" + e); }
            sleep(60 * 1000);
        }
    });
}
