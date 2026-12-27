#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PocketRM 游戏内热键守护（替代 Game & Watch 专用的 gw-hotkeys）。

为什么不用 /usr/libexec/banana/gw-hotkeys：
  那是给打过专用补丁的 mame-gnw 设计的：
    - 单按 F（松开）→ 发 SIGUSR1 (10)，MAME 用来开菜单，mkxp-z 收到直接被杀（rc=138）
    - 单按 L2      → 发 SIGUSR2 (12)，MAME 用来切功能，mkxp-z 收到直接被杀（rc=140）
    - 按 F 后按 L2 → 发 SIGWINCH (28)
  导致玩家单按 F 或单按 L2 都会强退游戏并误报 game_crash。

本守护做两件事：
  1. F (BTN_MODE = 316 / 0x13c) 与 START (BTN_START = 315 / 0x13b) 同时按住（不分先后顺序）
     → 先写 marker 标记文件，再给目标进程发 SIGTERM；3 秒内未退出再补 SIGKILL。
  2. R2 (BTN_TR2 = 313 / 0x139) 单独按住（仅在传了 --ff-file 时启用）：
     → 按下沿把倍率文件写为 4（固定 4x 快进），松开 R2 写回 1（恢复原速）；
     → 按键自动重复（val=2）忽略；L2 (BTN_TL2 = 312) 不参与快进。
  其余所有按键（单按 L2、单按 F、Select、方向键等）一律不触发任何信号，原样留给游戏使用。

目标进程自行退出时本守护立即自动退出，不留孤儿进程。
"""

import os
import select
import signal
import struct
import sys
import time

EV_KEY = 0x01
BTN_START = 0x13B   # 315
BTN_MODE = 0x13C    # 316（RG DS 掌机 F / Guide 键）
BTN_TL2 = 0x138     # 312（L2，不参与快进也不发信号）
BTN_TR2 = 0x139     # 313（R2，按住 4x 快进）
EVENT_STRUCT = struct.Struct("<qqHHi")  # 24 字节 Linux input_event (64-bit)
GRACE_SECONDS = 3.0


def log(msg):
    sys.stderr.write("[pocketrm-hotkeys] %s\n" % msg)
    sys.stderr.flush()


def pid_alive(pid):
    """存活且不是僵尸进程才算活着。"""
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    try:
        with open("/proc/%d/stat" % pid, "r") as f:
            data = f.read()
        return data.rsplit(")", 1)[1].strip()[0] != "Z"
    except Exception:
        return True


def _event_num(name):
    """event12 -> 12；解析不了排最后。"""
    try:
        return int(name[5:])
    except (ValueError, IndexError):
        return 10 ** 9


def find_joypad_devices():
    """按 BananaOS 手柄节点名找全部 evdev 节点（joypad / retrogame），按数字序号排序。

    不能只取字典序第一个：event10 会排在 event2 前面；且系统可能同时存在
    物理手柄与 uinput 虚拟手柄两个节点，全部监听才能不漏按键。
    """
    base = "/sys/class/input"
    try:
        names = sorted(os.listdir(base), key=lambda n: (_event_num(n), n))
    except OSError:
        return []
    found = []
    for name in names:
        if not name.startswith("event"):
            continue
        p = os.path.join(base, name, "device", "name")
        try:
            with open(p, "r") as f:
                devname = f.read().strip().lower()
        except OSError:
            continue
        if "joypad" in devname or "retrogame" in devname or "gamepad" in devname:
            path = os.path.join("/dev/input", name)
            if os.path.exists(path):
                found.append(path)
    return found


def handle_exit(pid, marker):
    log("F + Start pressed -> SIGTERM to %d" % pid)
    if marker:
        try:
            with open(marker, "w") as f:
                f.write("F+Start\n")
        except OSError:
            pass
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return 0
    deadline = time.time() + GRACE_SECONDS
    while time.time() < deadline:
        if not pid_alive(pid):
            return 0
        time.sleep(0.05)
    if pid_alive(pid):
        log("%d still running after %.0fs, SIGKILL" % (pid, GRACE_SECONDS))
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    return 0


def write_ff_state(path, mult):
    """原子写入快进倍率（1=正常速度，2/3/4=倍率档位），避免游戏读到半截内容。"""
    if not path:
        return
    tmp = "%s.%d.tmp" % (path, os.getpid())
    try:
        with open(tmp, "w") as f:
            f.write(str(int(mult)))
        os.replace(tmp, path)
    except OSError:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass


def run_loop(pid, marker, fds, close_fds, ff_file=None):
    """同时监听一组 evdev fd（物理手柄 + 虚拟手柄并存时不漏键）。"""
    if isinstance(fds, int):
        fds = [fds]
    fds = list(fds)
    held_f = False
    held_start = False
    held_r2 = False
    if ff_file:
        write_ff_state(ff_file, 1)
    bufs = {fd: b"" for fd in fds}
    try:
        while True:
            if not pid_alive(pid):
                return 0
            try:
                r, _, _ = select.select(fds, [], [], 1.0)
            except InterruptedError:
                continue
            for fd in r:
                try:
                    chunk = os.read(fd, 24 * 64)
                except BlockingIOError:
                    continue
                except OSError:
                    chunk = b""
                if not chunk:
                    # 某个节点断开/不可读则移除该 fd；若还有其他 fd 继续监听
                    if fd in fds:
                        fds.remove(fd)
                    continue
                bufs[fd] += chunk
                while len(bufs[fd]) >= EVENT_STRUCT.size:
                    ev = bufs[fd][:EVENT_STRUCT.size]
                    bufs[fd] = bufs[fd][EVENT_STRUCT.size:]
                    try:
                        _, _, etype, code, val = EVENT_STRUCT.unpack(ev)
                    except struct.error:
                        continue
                    if etype != EV_KEY or val == 2:
                        continue
                    if code == BTN_MODE:
                        held_f = val != 0
                    elif code == BTN_START:
                        held_start = val != 0
                    elif code == BTN_TR2:
                        new_r2 = val != 0
                        if ff_file and new_r2 != held_r2:
                            write_ff_state(ff_file, 4 if new_r2 else 1)
                            log("R2 %s" % ("fast forward 4x" if new_r2 else "restore 1x"))
                        held_r2 = new_r2
                    # L2 与其他所有按键一样绝不触发信号，也不影响 R2 快进
                    if held_f and held_start:
                        return handle_exit(pid, marker)
            if not fds:
                # 所有输入节点都失效了，守护静默等待游戏退出
                while pid_alive(pid):
                    time.sleep(1.0)
                return 0
    finally:
        if ff_file:
            write_ff_state(ff_file, 1)
        if close_fds:
            for fd in fds:
                try:
                    os.close(fd)
                except OSError:
                    pass


def main(argv):
    args = list(argv[1:])
    if not args or not args[0].isdigit():
        sys.stderr.write("usage: pocketrm-hotkeys.py PID [--marker PATH] [--device DEV] [--fd N] [--ff-file PATH]\n")
        return 2
    pid = int(args.pop(0))
    marker = None
    device = None
    test_fd = None
    ff_file = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--marker" and i + 1 < len(args):
            marker = args[i + 1]
            i += 2
        elif a == "--device" and i + 1 < len(args):
            device = args[i + 1]
            i += 2
        elif a == "--fd" and i + 1 < len(args):
            test_fd = int(args[i + 1])
            i += 2
        elif a == "--ff-file" and i + 1 < len(args):
            ff_file = args[i + 1]
            i += 2
        else:
            sys.stderr.write("unknown arg: %s\n" % a)
            return 2

    if marker and os.path.exists(marker):
        try:
            os.remove(marker)
        except OSError:
            pass

    if test_fd is not None:
        return run_loop(pid, marker, [test_fd], False, ff_file=ff_file)

    if device:
        devs = [device]
    else:
        devs = find_joypad_devices()
    if not devs:
        log("no joypad device found; hotkey daemon idle until game exit")
        while pid_alive(pid):
            time.sleep(1.0)
        return 0
    fds = []
    opened = []
    for dev in devs:
        try:
            fd = os.open(dev, os.O_RDONLY | os.O_NONBLOCK)
            fds.append(fd)
            opened.append(dev)
        except OSError as e:
            log("cannot open %s: %s" % (dev, e))
    if not fds:
        while pid_alive(pid):
            time.sleep(1.0)
        return 0
    log("listening on %s (F+Start quits; hold R2 ff=4x %s)" % (",".join(opened), "on" if ff_file else "off"))
    return run_loop(pid, marker, fds, True, ff_file=ff_file)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
