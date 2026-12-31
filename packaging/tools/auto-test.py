#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PocketRM 魔力宝贝掌机全自动测试器（PC 端编排）。

不用人碰掌机：PC 通过 SSH 完成一整局生命周期的自动化测试——
  1. 预检：掌机在线、游戏 zip 在位、banana-ui 在菜单、无残留 mkxp-z。
  2. 触发：把游戏路径写入 /run/banana/launch（banana-ui 官方外部启动入口，
     让 banana-ui 自己让渡 DRM master，避免 kmsdrm 秒退竞态）。
  3. 监控：掌机端探针每秒采集 mkxp-z RSS/Shmem、MemAvailable、session.log
     末行，每 10s 抓一次 /dev/fb0 原始帧缓冲（拉回 PC 转 PNG 人工核对画面）。
  4. 退出：向手柄 evdev 节点注入 F(BTN_MODE)+START → pocketrm-hotkeys 守护
     对引擎发 SIGTERM（与真人热键退出同一条干净路径）；超时兜底 TERM/KILL。
  5. 恢复验证：确认 banana-ui 菜单进程存活；归集 launcher.log 退出码行、
     内存峰值、dmesg OOM 增量，写 summary.json。
  6. 取证：把 metrics.csv / summary.json / fb-*.raw 全部拉回 PC，
     帧缓冲转成 PNG，最后打印多局汇总表。

用法（PC 上运行）：
  python auto-test.py [--rounds 3] [--stay 90]
      [--game /run/sd2/roms/rpgss/魔力宝贝单机版-PocketRM.zip]
      [--outdir autotest-results] [--host 192.168.1.58]

只读掌机游戏数据，不写存档内容、不导航游戏菜单，全程无人工干预。
"""
import argparse
import importlib.util
import json
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
# handheld-run.py 文件名带连字符，用 importlib 动态加载（SSH 自动重连封装）
_spec = importlib.util.spec_from_file_location(
    "handheld_run", os.path.join(HERE, "handheld-run.py"))
handheld_run = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(handheld_run)
connect, run = handheld_run.connect, handheld_run.run

try:
    from PIL import Image
    HAVE_PIL = True
except ImportError:
    HAVE_PIL = False

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- 掌机端探针
# 该脚本由编排器 SFTP 上传到掌机 /tmp/pocketrm-autotest-round.py 执行。
# 纯标准库；一局 = 触发 -> 监控 -> 热键注入退出 -> 归因，全部本地完成。
DEVICE_HELPER = r'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PocketRM 自动测试单局探针（在掌机上运行，root）。

退出码：0=干净退出(热键/TERM) 1=引擎提前退出 2=预检失败 3=兜底 KILL 4=启动超时
"""
import argparse, json, os, re, struct, subprocess, sys, time

EV_KEY, EV_SYN = 0x01, 0x00
BTN_START, BTN_MODE = 0x13B, 0x13C   # START / F(Guide)，与 pocketrm-hotkeys 一致
EVENT = struct.Struct("<qqHHi")      # 64-bit input_event = 24 字节
APP = "/data/store/apps/pocketrm"
STATUS_FILE = "/data/roms/rpgss/.pocketrm-exit.status"


def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def sh(cmd, timeout=20):
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           timeout=timeout)
        return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()
    except Exception as ex:
        return -1, "", str(ex)


def sanitize_id(stem):
    try:
        s = re.sub(r"[^\w.-]+", "_", stem).strip("._-")
        return s or "pocketrm-game"
    except Exception:
        return "pocketrm-game"


def save_root_for(game):
    if game.startswith("/run/sd2/") and os.path.isdir("/run/sd2/roms/savestates"):
        return "/run/sd2/roms/savestates/rpgss"
    return "/data/roms/savestates/rpgss"


def log_paths(game):
    stem = os.path.basename(game)
    stem = stem[:-4] if stem.lower().endswith(".zip") else stem
    save = os.path.join(save_root_for(game), sanitize_id(stem), "logs")
    return (os.path.join(save, "launcher.log"),
            os.path.join(save, "session.log"),
            os.path.join(save, "last-line.txt"))


def tail(path, n=1):
    rc, out, _ = sh("tail -n %d %s 2>/dev/null" % (n, json_shell_quote(path)))
    return out


def json_shell_quote(s):
    return "'" + s.replace("'", "'\\''") + "'"


def engine_pid():
    # [z] 方括号技巧：避免 pgrep -f 匹配到自身 shell 的命令行
    rc, out, _ = sh("pgrep -f 'runtime/mkxp-[z]'")
    return int(out.split()[0]) if rc == 0 and out else None


def launcher_pid():
    try:
        with open("/run/banana/game.pid") as f:
            return int(f.read().strip())
    except Exception:
        return None


def read_status(pid):
    st = {"VmRSS": 0, "VmShmem": 0}
    try:
        with open("/proc/%d/status" % pid) as f:
            for line in f:
                for k in st:
                    if line.startswith(k):
                        st[k] = int(line.split()[1])
    except Exception:
        pass
    return st


def mem_available_kb():
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable"):
                    return int(line.split()[1])
    except Exception:
        pass
    return -1


def oom_count():
    rc, out, _ = sh("dmesg 2>/dev/null | grep -c 'Out of memory'")
    try:
        return int(out)
    except Exception:
        return -1


def find_joypads():
    found = []
    base = "/sys/class/input"
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return found
    for name in names:
        if not name.startswith("event"):
            continue
        try:
            with open(os.path.join(base, name, "device", "name")) as f:
                dev = f.read().strip().lower()
        except OSError:
            continue
        if "joypad" in dev or "retrogame" in dev or "gamepad" in dev:
            p = os.path.join("/dev/input", name)
            if os.path.exists(p):
                found.append(p)
    return found


def inject_hotkey(devs):
    """注入 F+START 同时按住 0.6s 后松开（模拟真人热键退出）。"""
    now = time.time()
    evs = []
    for code, val in ((BTN_MODE, 1), (BTN_START, 1)):
        evs.append(EVENT.pack(int(now), int(now * 1e6) % 1000000, EV_KEY, code, val))
    evs.append(EVENT.pack(int(now), int(now * 1e6) % 1000000, EV_SYN, 0, 0))
    down = b"".join(evs)
    up = b"".join([
        EVENT.pack(int(now), int(now * 1e6) % 1000000, EV_KEY, BTN_MODE, 0),
        EVENT.pack(int(now), int(now * 1e6) % 1000000, EV_KEY, BTN_START, 0),
        EVENT.pack(int(now), int(now * 1e6) % 1000000, EV_SYN, 0, 0),
    ])
    ok = []
    for d in devs:
        try:
            with open(d, "wb", buffering=0) as f:
                f.write(down)
                time.sleep(0.6)
                f.write(up)
            ok.append(d)
        except Exception as ex:
            log("inject %s failed: %s" % (d, ex))
    return ok


def fb_capture(outdir, seq):
    """抓一帧 /dev/fb0 原始数据 + 几何信息，成功返回文件名。"""
    fb = "/dev/fb0"
    if not os.path.exists(fb):
        return None
    meta = {}
    for key, path in (("bpp", "/sys/class/graphics/fb0/bits_per_pixel"),
                      ("vsize", "/sys/class/graphics/fb0/virtual_size"),
                      ("stride", "/sys/class/graphics/fb0/stride"),
                      ("name", "/sys/class/graphics/fb0/name")):
        try:
            with open(path) as f:
                meta[key] = f.read().strip()
        except OSError:
            pass
    try:
        size = os.path.getsize(fb)
        with open(fb, "rb") as f:
            data = f.read()
        name = "fb-%02d.raw" % seq
        with open(os.path.join(outdir, name), "wb") as f:
            f.write(data)
        with open(os.path.join(outdir, name + ".meta"), "w") as f:
            json.dump(dict(meta, size=size), f)
        return name
    except Exception as ex:
        log("fb capture failed: %s" % ex)
        return None


def collect_shots(outdir, logs_dir, S):
    """移除 autoshot 标记并把游戏内截图补丁产出的 shot-*.png 收进 outdir。"""
    marker = os.path.join(logs_dir, ".autoshot")
    try:
        os.remove(marker)
    except OSError:
        pass
    shots = []
    try:
        diag = os.path.join(logs_dir, ".autoshot-diag")
        if os.path.exists(diag):
            with open(diag) as f:
                log("autoshot 诊断: " + f.read().strip())
            os.remove(diag)
        for name in os.listdir(logs_dir):
            if name.startswith("shot-") and name.endswith(".png"):
                dst = os.path.join(outdir, name)
                with open(os.path.join(logs_dir, name), "rb") as f:
                    data = f.read()
                if len(data) > 20 * 1024 * 1024:
                    continue
                with open(dst, "wb") as f:
                    f.write(data)
                shots.append(name)
    except OSError:
        pass
    S["shots"] = shots


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True)
    ap.add_argument("--stay", type=int, default=90)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--wait-launch", type=int, default=75)
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)
    S = {"game": args.game, "stay": args.stay, "outdir": args.outdir}

    # ---- 预检 ----
    if not os.path.isfile(args.game):
        log("预检失败：游戏不存在 %s" % args.game)
        S["verdict"] = "preflight-no-game"
        json.dump(S, open(os.path.join(args.outdir, "summary.json"), "w"),
                  ensure_ascii=False, indent=1)
        sys.exit(2)
    if engine_pid():
        log("预检失败：mkxp-z 已在运行")
        S["verdict"] = "preflight-engine-running"
        json.dump(S, open(os.path.join(args.outdir, "summary.json"), "w"),
                  ensure_ascii=False, indent=1)
        sys.exit(2)
    LAUNCHER_LOG, SESS_LOG, LAST_LINE = log_paths(args.game)
    LOGS_DIR = os.path.dirname(LAUNCHER_LOG)
    oom0 = oom_count()
    S["oom_before"] = oom0
    log("预检 OK | OOM 基线=%s | MemAvailable=%dKB" %
        (oom0, mem_available_kb()))

    # ---- 开启画面取证开关（028-autoshot.rb 识别 .autoshot 标记）----
    try:
        with open(os.path.join(LOGS_DIR, ".autoshot"), "w") as f:
            f.write("auto-test\n")
    except OSError:
        log("无法写 .autoshot 标记，本轮无游戏内截图")

    # ---- 触发 /run/banana/launch（banana-ui 官方外部启动入口）----
    # 原子写入：banana-ui 轮询该文件，open("w") 的截断窗口会让它读到空路径
    # （真机日志 "no game at "，2026-12-31 定位）。写临时文件后 rename。
    _tmp = "/run/banana/.launch.tmp"
    with open(_tmp, "w") as f:
        f.write(args.game + "\n")
    os.replace(_tmp, "/run/banana/launch")
    log("已写入 /run/banana/launch，等待引擎出现…")
    t0 = time.time()
    pid = None
    while time.time() - t0 < args.wait_launch:
        pid = engine_pid()
        if pid:
            break
        time.sleep(1)
    if not pid:
        S["verdict"] = "launch-timeout"
        S["launcher_tail"] = tail(LAUNCHER_LOG, 8)
        collect_shots(args.outdir, LOGS_DIR, S)
        json.dump(S, open(os.path.join(args.outdir, "summary.json"), "w"),
                  ensure_ascii=False, indent=1)
        log("启动超时（%ds 内 mkxp-z 未出现）" % args.wait_launch)
        sys.exit(4)
    S["engine_pid"] = pid
    log("引擎出现 pid=%d（等待 %.1fs）" % (pid, time.time() - t0))

    # ---- 监控循环 ----
    metrics = open(os.path.join(args.outdir, "metrics.csv"), "w")
    metrics.write("t,pid,vmrss_kb,shmem_kb,memavail_kb,last_line\n")
    peak_rss = peak_shmem = 0
    min_avail = 1 << 62
    fb_seq = 0
    t0 = time.time()
    reason = "stay-done"
    while True:
        el = time.time() - t0
        st = read_status(pid)
        avail = mem_available_kb()
        line = tail(SESS_LOG).replace(",", ";").replace("\n", " ")[:180]
        metrics.write("%d,%d,%d,%d,%d,%s\n" %
                      (int(el), pid, st["VmRSS"], st["VmShmem"], avail, line))
        metrics.flush()
        peak_rss = max(peak_rss, st["VmRSS"])
        peak_shmem = max(peak_shmem, st["VmShmem"])
        if 0 <= avail < min_avail:
            min_avail = avail
        if int(el) % 10 < 1.5 and fb_capture(args.outdir, fb_seq):
            log("fb 抓帧 #%d @%ds" % (fb_seq, int(el)))
            fb_seq += 1
        if not st["VmRSS"]:
            reason = "engine-early-exit"
            log("引擎提前退出 @%ds（可能崩溃/被杀）" % int(el))
            break
        if el >= args.stay:
            break
        time.sleep(1)
    S["peak_rss_kb"], S["peak_shmem_kb"] = peak_rss, peak_shmem
    S["min_mem_available_kb"] = min_avail if min_avail < (1 << 62) else -1
    S["fb_frames"] = fb_seq
    S["ran_seconds"] = int(time.time() - t0)

    # ---- 退出：先热键注入（干净路径），超时兜底 TERM/KILL ----
    S["exit_method"] = None
    if reason == "stay-done":
        devs = find_joypads()
        log("热键注入目标：%s" % (devs or "无"))
        ok = inject_hotkey(devs) if devs else []
        S["exit_method"] = "hotkey" if ok else None
        for _ in range(12):
            if not read_status(pid)["VmRSS"]:
                break
            time.sleep(1)
        if read_status(pid)["VmRSS"]:
            log("热键未退出，兜底 TERM launcher")
            lp = launcher_pid()
            if lp:
                sh("kill -TERM %d" % lp)
            S["exit_method"] = "term-fallback"
            for _ in range(15):
                if not read_status(pid)["VmRSS"]:
                    break
                time.sleep(1)
        if read_status(pid)["VmRSS"]:
            log("TERM 未退出，兜底 KILL")
            sh("kill -KILL %d" % pid)
            S["exit_method"] = "kill-fallback"
            reason = "killed"
    else:
        lp = launcher_pid()
        if lp:
            sh("kill -TERM %d 2>/dev/null" % lp)
        time.sleep(3)
    time.sleep(2)
    S["engine_gone"] = not read_status(pid)["VmRSS"]

    # ---- 归因 ----
    S["oom_after"] = oom_count()
    S["oom_delta"] = (S["oom_after"] - oom0) if S["oom_after"] >= 0 and oom0 >= 0 else None
    rc, out, _ = sh("pgrep -f 'banana-[u]i' >/dev/null && echo yes || echo no")
    S["banana_ui_alive"] = out == "yes"
    S["launcher_exit_line"] = tail(LAUNCHER_LOG, 30)
    S["session_tail"] = tail(SESS_LOG, 8)
    S["last_line"] = tail(LAST_LINE)
    S["verdict"] = ("clean-exit" if reason == "stay-done" and S["engine_gone"]
                    else reason)
    if S["verdict"] == "stay-done":
        S["verdict"] = "exit-incomplete"
    # 恢复后的菜单帧也抓一张
    if fb_capture(args.outdir, 99):
        S["fb_frames"] += 1
    collect_shots(args.outdir, LOGS_DIR, S)
    json.dump(S, open(os.path.join(args.outdir, "summary.json"), "w"),
              ensure_ascii=False, indent=1)
    log("round 完成 verdict=%s exit_method=%s peakRSS=%dKB peakShmem=%dKB "
        "minAvail=%sKB oomDelta=%s uiAlive=%s shots=%s" %
        (S["verdict"], S["exit_method"], S["peak_rss_kb"], S["peak_shmem_kb"],
         S["min_mem_available_kb"], S["oom_delta"], S["banana_ui_alive"],
         len(S.get("shots", []))))
    sys.exit(0 if S["verdict"] == "clean-exit" else 1)


if __name__ == "__main__":
    main()
'''


def convert_fb_raws(round_dir):
    """把掌机拉回的 fb-*.raw 按 meta 转成 PNG（RGB565/888/8888 自动判断）。"""
    if not HAVE_PIL:
        return []
    made = []
    for name in sorted(os.listdir(round_dir)):
        if not name.endswith(".raw"):
            continue
        raw = os.path.join(round_dir, name)
        meta_p = raw + ".meta"
        if not os.path.exists(meta_p):
            continue
        try:
            meta = json.load(open(meta_p))
            w, h = (int(x) for x in str(meta.get("vsize", "640,480")).split(",")[:2])
            bpp = int(meta.get("bpp", "16"))
            img = Image.new("RGB", (w, h))
            data = open(raw, "rb").read()
            need = w * h * (bpp // 8)
            if len(data) < need:
                continue
            if bpp == 16:
                img = Image.frombytes("RGB", (w, h), data[:need], "raw", "BGR;16")
            elif bpp == 32:
                img = Image.frombytes("RGBA", (w, h), data[:need], "raw", "BGRA")
                img = img.convert("RGB")
            elif bpp == 24:
                img = Image.frombytes("RGB", (w, h), data[:need], "raw", "BGR")
            png = raw[:-4] + ".png"
            img.save(png)
            made.append(png)
        except Exception as ex:  # noqa: BLE001
            print("  fb 转换失败 %s: %s" % (name, ex))
    return made


def pull_dir(sftp, remote_dir, local_dir):
    os.makedirs(local_dir, exist_ok=True)
    pulled = 0
    for name in sftp.listdir(remote_dir):
        rp = remote_dir + "/" + name
        try:
            if sftp.stat(rp).st_size > 20 * 1024 * 1024:
                continue
        except IOError:
            continue
        sftp.get(rp, os.path.join(local_dir, name))
        pulled += 1
    return pulled


def main():
    ap = argparse.ArgumentParser(description="PocketRM 掌机全自动测试")
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--stay", type=int, default=90)
    ap.add_argument("--game", default="/run/sd2/roms/rpgss/魔力宝贝单机版-PocketRM.zip")
    ap.add_argument("--host", default="192.168.1.58")
    ap.add_argument("--outdir", default=os.path.join(
        HERE, "autotest-results", time.strftime("%Y%m%d-%H%M%S")))
    ap.add_argument("--helper-only", action="store_true",
                    help="只做预检不上传不执行")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    print("== PocketRM 掌机自动测试 ==")
    print("目标: %s | 局数=%d 每局=%ds | 游戏=%s" %
          (args.host, args.rounds, args.stay, args.game))
    c = connect()
    sftp = c.open_sftp()
    print("SSH 已连接")

    # 远端预检
    checks = {
        "game": "test -f '%s' && echo yes || echo no" % args.game,
        "banana-ui": "pgrep -f 'banana-[u]i' >/dev/null && echo yes || echo no",
        "mkxp-z": "pgrep -f 'runtime/mkxp-[z]' >/dev/null && echo yes || echo no",
        "launch-iface": "test -d /run/banana && echo yes || echo no",
        "fb0": "test -c /dev/fb0 && echo yes || echo no",
        "autoshot-patch": ("test -f /data/store/apps/pocketrm/patches/028-autoshot.rb"
                           " && echo yes || echo no"),
        "mem": "grep MemAvailable /proc/meminfo",
    }
    ok = True
    for k, cmd in checks.items():
        out, _ = run(c, cmd, 15)
        print("  预检 %-12s %s" % (k, out.splitlines()[0] if out else "?"))
        if k == "game" and out.strip() == "no":
            ok = False
        if k == "banana-ui" and out.strip() == "no":
            ok = False
        if k == "mkxp-z" and out.strip() == "yes":
            ok = False
    if not ok:
        print("预检未通过，终止（游戏缺失 / banana-ui 不在菜单 / 引擎残留）")
        sys.exit(2)
    print("预检通过，上传探针…")
    helper_path = os.path.join(HERE, "_autotest_device_helper.py")
    with open(helper_path, "w", encoding="utf-8") as f:
        f.write(DEVICE_HELPER)
    if not args.helper_only:
        sftp.put(helper_path,
                 "/tmp/pocketrm-autotest-round.py")
        run(c, "chmod 755 /tmp/pocketrm-autotest-round.py", 10)

    rows = []
    for r in range(1, args.rounds + 1):
        print("\n===== 第 %d/%d 局 =====" % (r, args.rounds))
        rdir = "round-%d" % r
        remote_rdir = "/tmp/pocketrm-autotest/" + rdir
        run(c, "rm -rf %s && mkdir -p %s" % (remote_rdir, remote_rdir), 15)
        cmd = ("python3 /tmp/pocketrm-autotest-round.py --game '%s' "
               "--stay %d --outdir %s" % (args.game, args.stay, remote_rdir))
        t0 = time.time()
        _, o, e = c.exec_command(cmd, timeout=args.stay + 240)
        out = o.read().decode("utf-8", "replace")
        err = e.read().decode("utf-8", "replace")
        rc = o.channel.recv_exit_status()
        for line in out.splitlines():
            print("  [掌机] " + line)
        if err:
            print("  [掌机ERR] " + err[-500:])
        pulled = pull_dir(sftp, remote_rdir, os.path.join(args.outdir, rdir))
        pngs = convert_fb_raws(os.path.join(args.outdir, rdir))
        sp = os.path.join(args.outdir, rdir, "summary.json")
        sj = json.load(open(sp)) if os.path.exists(sp) else {"verdict": "no-summary"}
        rows.append((r, sj, time.time() - t0))
        print("  取证 %d 个文件（含 %d 张 PNG）-> %s" %
              (pulled, len(pngs), os.path.join(args.outdir, rdir)))

    # 汇总
    print("\n===== 汇总 =====")
    print("%-6s %-16s %-14s %-12s %-12s %-10s %-8s" %
          ("round", "verdict", "exit_method", "peakRSS(MB)", "peakShm(MB)",
           "minAvail(MB)", "OOM"))
    for r, sj, dur in rows:
        print("%-6d %-16s %-14s %-12s %-12s %-10s %-8s  (%.0fs)" % (
            r, sj.get("verdict"), sj.get("exit_method"),
            "%.1f" % (sj.get("peak_rss_kb", 0) / 1024.0),
            "%.1f" % (sj.get("peak_shmem_kb", 0) / 1024.0),
            "%.0f" % (sj.get("min_mem_available_kb", 0) / 1024.0),
            sj.get("oom_delta"), dur))
    verdicts = [sj.get("verdict") for _, sj, _ in rows]
    clean = verdicts.count("clean-exit")
    print("\n结论: %d/%d 局干净退出。证据目录: %s" % (clean, len(rows), args.outdir))
    # 写总摘要
    with open(os.path.join(args.outdir, "TOTAL-SUMMARY.txt"), "w",
              encoding="utf-8") as f:
        f.write("PocketRM 掌机自动测试 %s\n目标=%s 游戏=%s rounds=%d stay=%ds\n\n"
                % (time.strftime("%F %T"), args.host, args.game,
                   args.rounds, args.stay))
        for r, sj, dur in rows:
            f.write(json.dumps(sj, ensure_ascii=False, indent=1) + "\n\n")
    c.close()


if __name__ == "__main__":
    main()
