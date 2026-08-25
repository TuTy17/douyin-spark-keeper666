"ui";

/**
 * 火花守护者 · 安卓版（基于 AutoX.js 无障碍服务）
 * 多账号版：利用抖音 APP 内置的「切换账号」自动切换后分别续火花
 * 使用方法见同目录《使用说明.md》
 */

ui.layout(
    '<scroll xmlns:android="http://schemas.android.com/apk/res/android">' +
    '  <vertical padding="16" background="#f5f6fa">' +
    '    <horizontal gravity="center" marginBottom="8">' +
    '      <text text="🔥 火花守护者" textSize="22sp" textStyle="bold"/>' +
    '    </horizontal>' +
    '    <text text="账号与好友（多账号：账号昵称&gt;好友1,好友2 每行一个；单账号：直接每行一个好友昵称）" textSize="12sp" textColor="#666666" marginTop="8"/>' +
    '    <input id="groups" height="150" gravity="top" bg="#ffffff" marginTop="4"/>' +
    '    <text text="消息模板（每行一条，随机发送，支持 {昵称}，所有账号共用）" textSize="13sp" textColor="#666666" marginTop="10"/>' +
    '    <input id="templates" height="100" gravity="top" bg="#ffffff" marginTop="4"/>' +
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
    '    <input id="logBox" height="180" gravity="top" bg="#101826" color="#cbd5e1" textSize="11sp" enabled="false" marginTop="4"/>' +
    '    <text text="多账号需先在抖音APP内登录并添加（我-设置-切换账号-添加账号）。仅供学习交流，勿用于营销，账号风险自担。" textSize="11sp" textColor="#999999" marginTop="10" gravity="center"/>' +
    '  </vertical>' +
    '</scroll>'
);

var storage = storages.create("spark_helper");
var busy = false;
var LOG_LINES = [];

var DEFAULT_CFG = {
    enabled: true,
    accountLines: [],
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

function trimStr(s) { return String(s).replace(/^\s+|\s+$/g, ""); }

function splitLines(s) {
    var arr = String(s).split("\n");
    var out = [];
    for (var i = 0; i < arr.length; i++) {
        var t = trimStr(arr[i]);
        if (t) out.push(t);
    }
    return out;
}

function splitNames(s) {
    var arr = String(s).split(/[，,、]/);
    var out = [];
    for (var i = 0; i < arr.length; i++) {
        var t = trimStr(arr[i]);
        if (t) out.push(t);
    }
    return out;
}

function parseGroups(lines) {
    var groups = [];
    for (var i = 0; i < lines.length; i++) {
        var line = trimStr(lines[i]);
        if (!line || line.charAt(0) === "#") continue;
        var idx = line.indexOf(">");
        if (idx < 0) idx = line.indexOf("＞");
        if (idx < 0) {
            groups.push({ account: "", friends: splitNames(line) });
        } else {
            var acc = trimStr(line.substring(0, idx));
            var frs = splitNames(line.substring(idx + 1));
            if (acc && frs.length) groups.push({ account: acc, friends: frs });
        }
    }
    return groups;
}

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
    if ((!cfg.accountLines || !cfg.accountLines.length) && cfg.friends && cfg.friends.length) {
        cfg.accountLines = cfg.friends.slice();
    }
    return cfg;
}

function fillUi() {
    var cfg = loadCfg();
    ui.groups.setText((cfg.accountLines || []).join("\n"));
    ui.templates.setText(cfg.templates.join("\n"));
    ui.startHour.setText(String(cfg.startHour));
    ui.endHour.setText(String(cfg.endHour));
    ui.minGap.setText(String(cfg.minGapSec));
    ui.maxGap.setText(String(cfg.maxGapSec));
    ui.enabled.setChecked(cfg.enabled);
}

function cfgFromUi() {
    var cfg = loadCfg();
    var gl = splitLines(ui.groups.getText());
    if (gl.length) cfg.accountLines = gl;
    var tpls = splitLines(ui.templates.getText());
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

function getDoneMap(key) {
    var raw = storage.get("done_" + key, null);
    if (!raw) return {};
    try { return JSON.parse(raw); } catch (e) { return {}; }
}

function saveDoneMap(key, map) {
    storage.put("done_" + key, JSON.stringify(map));
}

function formatDate(d) {
    return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
}

function switchAccount(target) {
    var meTab = text("我").findOne(6000) || desc("我").findOne(3000);
    if (!meTab) { appendLog("切换账号：未找到「我」入口"); return false; }
    meTab.click();
    sleep(random(1500, 2500));

    var menuBtn = desc("菜单").findOne(2000) || desc("设置").findOne(1500) || idContains("menu").findOne(1200);
    if (menuBtn) { menuBtn.click(); sleep(random(1200, 2000)); }

    var settings = text("设置").findOne(3000);
    if (!settings) { appendLog("切换账号：未找到「设置」入口"); back(); return false; }
    settings.click();
    sleep(random(1500, 2500));

    var entry = text("切换账号").findOne(2500) || textContains("切换账号").findOne(1500);
    if (!entry) {
        var sec = text("账号与安全").findOne(2000);
        if (sec) {
            sec.click();
            sleep(random(1200, 2000));
            entry = text("切换账号").findOne(3000);
        }
    }
    if (!entry) {
        appendLog("切换账号：未找到「切换账号」入口（请核对你抖音版本的路径）");
        back();
        back();
        return false;
    }
    entry.click();
    sleep(random(1500, 2500));

    var targetItem = textContains(target).findOne(5000);
    if (!targetItem) {
        appendLog("切换账号：账号列表中未找到「" + target + "」");
        back();
        back();
        return false;
    }
    targetItem.click();
    sleep(random(3500, 5500));

    var confirmBtn = text("确认").findOne(1200) || text("确定").findOne(800) || text("切换").findOne(800);
    if (confirmBtn) { confirmBtn.click(); sleep(random(3000, 5000)); }

    back();
    sleep(random(1000, 1800));
    var verified = textContains(target).findOnce() !== null;
    appendLog("切换账号 → " + target + (verified ? " ✔" : "（已执行，未校验到昵称）"));
    return true;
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
        var groups = parseGroups(cfg.accountLines || []);
        if (!groups.length) { appendLog("账号与好友列表为空"); return; }
        var today = formatDate(new Date());
        var multi = groups.length > 1 || (groups[0] && groups[0].account);
        for (var g = 0; g < groups.length; g++) {
            var grp = groups[g];
            var key = today + "|" + (grp.account || "默认");
            if (grp.account && multi) {
                appendLog("== 准备切换到账号：" + grp.account);
                var switched = false;
                try { switched = switchAccount(grp.account); } catch (e) { appendLog("切换异常：" + e); }
                if (!switched) { appendLog("账号切换失败，跳过：" + grp.account); continue; }
            }
            var doneMap = manual ? {} : getDoneMap(key);
            for (var i = 0; i < grp.friends.length; i++) {
                var name = grp.friends[i];
                if (!manual && doneMap[name]) { appendLog("跳过（今天已发）：" + name); continue; }
                var msg = pickMsg(cfg.templates, name);
                var ok = false;
                try { ok = sendToOne(name, msg); } catch (e) { appendLog(name + ": 异常 " + e); }
                appendLog((ok ? "✔ 成功 " : "✘ 失败 ") + (grp.account ? "[" + grp.account + "] " : "") + name + " -> " + msg);
                if (ok) { doneMap[name] = true; saveDoneMap(key, doneMap); }
                if (i < grp.friends.length - 1) {
                    var gap = cfg.minGapSec + Math.random() * Math.max(0, cfg.maxGapSec - cfg.minGapSec);
                    sleep(gap * 1000);
                }
            }
            if (g < groups.length - 1) {
                sleep(random(30000, 60000));
            }
        }
        appendLog("本轮执行完毕");
    } catch (e) {
        appendLog("执行异常：" + e);
    } finally {
        busy = false;
    }
}

function tick() {
    var cfg = loadCfg();
    var groups = parseGroups(cfg.accountLines || []);
    if (!cfg.enabled || !groups.length) return;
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
    if (nowMin >= Number(plan) && storage.get("done_" + today + "_day", "") !== "yes") {
        storage.put("done_" + today + "_day", "yes");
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
        toast("配置已保存");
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
