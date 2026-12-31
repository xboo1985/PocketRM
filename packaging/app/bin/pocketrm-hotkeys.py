#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PocketRM 游戏内热键守护 + 摇杆虚拟鼠标（替代 Game & Watch 专用的 gw-hotkeys）。

为什么不用 /usr/libexec/banana/gw-hotkeys：
  那是给打过专用补丁的 mame-gnw 设计的：
    - 单按 F（松开）→ 发 SIGUSR1 (10)，MAME 用来开菜单，mkxp-z 收到直接被杀（rc=138）
    - 单按 L2      → 发 SIGUSR2 (12)，MAME 用来切功能，mkxp-z 收到直接被杀（rc=140）
    - 按 F 后按 L2 → 发 SIGWINCH (28)
  导致玩家单按 F 或单按 L2 都会强退游戏并误报 game_crash。

本守护做三件事：
  1. F (BTN_MODE = 316 / 0x13c) 与 START (BTN_START = 315 / 0x13b) 同时按住（不分先后顺序）
     → 先写 marker 标记文件，再给目标进程发 SIGTERM；3 秒内未退出再补 SIGKILL。
  2. R2 (BTN_TR2 = 313 / 0x139) 单独按住（仅在传了 --ff-file 时启用）：
     → 按下沿把倍率文件写为 4（固定 4x 快进），松开 R2 写回 1（恢复原速）；
     → 按键自动重复（val=2）忽略；L2 (BTN_TL2 = 312) 不参与快进。
  3. 摇杆虚拟鼠标（仅在传了 --vmouse-state PATH 时启用）：
     RG DS Plus 只有一个物理摇杆（ABS_X/ABS_Y, ±1800；ABS_RX/ABS_RY 是未焊接的空 ADC
     通道，会随左摇杆漂移，绝不读取）。摇杆按死区+非线性曲线积分到 640×480 逻辑光标，
     原子写入状态文件 "enabled x y buttons\\n"，供 Ruby 补丁 025-virtual-mouse.rb
     喂给魔力宝贝等使用 Win32API 鼠标的游戏：
       摇杆按下（L3 0x13d / R3 0x13e 任一，兼容单摇杆只报其中一个）= 鼠标左键
       L2 (0x138) = 鼠标右键（单摇杆掌机无右摇杆，故不依赖 R3 做右键）
       SELECT + L (0x13a + 0x136) = 切换虚拟鼠标开关（默认开启，关掉后摇杆纯方向键）
     不 grab 设备、不注入 uinput，SDL 照常接收全部手柄事件，零额外进程。

其余所有按键（单按 L2、单按 F 等）一律不触发任何信号，原样留给游戏使用。
目标进程自行退出时本守护立即自动退出，不留孤儿进程。
"""

import os
import select
import signal
import struct
import sys
import time

EV_KEY = 0x01
EV_ABS = 0x03
BTN_START = 0x13B   # 315
BTN_MODE = 0x13C    # 316（RG DS 掌机 F / Guide 键）
BTN_SELECT = 0x13A  # 314
BTN_L = 0x136       # 310（L1，与 SELECT 组合切换虚拟鼠标）
BTN_TL2 = 0x138     # 312（L2，不参与快进也不发信号；虚拟鼠标模式 = 鼠标右键）
BTN_TR2 = 0x139     # 313（R2，按住 4x 快进）
BTN_L3 = 0x13D      # 317（摇杆按下之一 = 鼠标左键）
BTN_R3 = 0x13E      # 318（摇杆按下之一 = 鼠标左键；单摇杆机型可能不报此码）
ABS_X = 0x00        # 唯一物理摇杆 X（±1800）
ABS_Y = 0x01        # 唯一物理摇杆 Y（±1800）
STICK_DEADZONE = 220
STICK_MAX = 1800
VMOUSE_SPEED = 360.0   # 满推 360 px/s（640×480 逻辑坐标，约 1.8s 横穿全屏）
VMOUSE_W = 640
VMOUSE_H = 480
TICK = 0.016           # ~60Hz 光标积分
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


def write_vmouse_state(path, enabled, x, y, buttons):
    """原子写入虚拟鼠标状态：enabled x y buttons（buttons bit0=左键 bit1=右键）。"""
    if not path:
        return
    tmp = "%s.%d.tmp" % (path, os.getpid())
    try:
        with open(tmp, "w") as f:
            f.write("%d %d %d %d\n" % (1 if enabled else 0, int(x), int(y), int(buttons)))
        os.replace(tmp, path)
    except OSError:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass


def clear_vmouse_state(path):
    if path:
        try:
            os.remove(path)
        except OSError:
            pass


def stick_speed(value):
    """死区 + 1.4 次幂曲线：轻推精细瞄准，满推快速到达。"""
    a = abs(value)
    if a <= STICK_DEADZONE:
        return 0.0
    m = min(1.0, (a - STICK_DEADZONE) / float(STICK_MAX - STICK_DEADZONE))
    return (1.0 if value > 0 else -1.0) * (m ** 1.4)


def run_loop(pid, marker, fds, close_fds, ff_file=None, vmouse_state=None):
    """同时监听一组 evdev fd（物理手柄 + 虚拟手柄并存时不漏键）。"""
    if isinstance(fds, int):
        fds = [fds]
    fds = list(fds)
    held_f = False
    held_start = False
    held_r2 = False
    held_select = False
    held_l = False
    held_l3 = False
    held_r3 = False
    held_l2 = False
    axis_x = 0
    axis_y = 0
    vmouse_enabled = True
    mx = VMOUSE_W / 2.0
    my = VMOUSE_H / 2.0
    last_vmouse = None
    prev_combo = False
    if ff_file:
        write_ff_state(ff_file, 1)
    if vmouse_state:
        clear_vmouse_state(vmouse_state)
        write_vmouse_state(vmouse_state, vmouse_enabled, mx, my, 0)
    bufs = {fd: b"" for fd in fds}
    last_tick = time.monotonic()
    try:
        while True:
            if not pid_alive(pid):
                return 0
            now = time.monotonic()
            dt = min(0.05, max(0.0, now - last_tick))
            last_tick = now
            timeout = TICK if vmouse_state else 1.0
            try:
                r, _, _ = select.select(fds, [], [], timeout)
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
                    if etype == EV_ABS:
                        if code == ABS_X:
                            axis_x = val
                        elif code == ABS_Y:
                            axis_y = val
                        continue
                    if etype != EV_KEY or val == 2:
                        continue
                    pressed = val != 0
                    if code == BTN_MODE:
                        held_f = pressed
                    elif code == BTN_START:
                        held_start = pressed
                    elif code == BTN_TR2:
                        if ff_file and pressed != held_r2:
                            write_ff_state(ff_file, 4 if pressed else 1)
                            log("R2 %s" % ("fast forward 4x" if pressed else "restore 1x"))
                        held_r2 = pressed
                    elif code == BTN_SELECT:
                        held_select = pressed
                    elif code == BTN_L:
                        held_l = pressed
                    elif code == BTN_TL2:
                        held_l2 = pressed
                    elif code == BTN_L3:
                        held_l3 = pressed
                    elif code == BTN_R3:
                        held_r3 = pressed
                    # L2 与其他所有按键一样绝不触发信号，也不影响 R2 快进
                    if held_f and held_start:
                        return handle_exit(pid, marker)
            if vmouse_state:
                combo = held_select and held_l
                if combo and not prev_combo:
                    vmouse_enabled = not vmouse_enabled
                    log("virtual mouse %s" % ("ON (stick=cursor, stick-press=left, L2=right)" if vmouse_enabled else "OFF (stick=d-pad)"))
                prev_combo = combo
                if vmouse_enabled:
                    vx = stick_speed(axis_x)
                    vy = stick_speed(axis_y)
                    if vx or vy:
                        mx = max(0.0, min(VMOUSE_W - 1, mx + vx * VMOUSE_SPEED * dt))
                        my = max(0.0, min(VMOUSE_H - 1, my + vy * VMOUSE_SPEED * dt))
                buttons = (1 if (held_l3 or held_r3) else 0) | (2 if held_l2 else 0)
                cur = (vmouse_enabled, int(mx), int(my), buttons)
                if cur != last_vmouse:
                    write_vmouse_state(vmouse_state, *cur)
                    last_vmouse = cur
            if not fds:
                # 所有输入节点都失效了，守护静默等待游戏退出
                while pid_alive(pid):
                    time.sleep(1.0)
                return 0
    finally:
        if ff_file:
            write_ff_state(ff_file, 1)
        clear_vmouse_state(vmouse_state)
        if close_fds:
            for fd in fds:
                try:
                    os.close(fd)
                except OSError:
                    pass


def main(argv):
    args = list(argv[1:])
    if not args or not args[0].isdigit():
        sys.stderr.write("usage: pocketrm-hotkeys.py PID [--marker PATH] [--device DEV] [--fd N] [--ff-file PATH] [--vmouse-state PATH]\n")
        return 2
    pid = int(args.pop(0))
    marker = None
    device = None
    test_fd = None
    ff_file = None
    vmouse_state = None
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
        elif a == "--vmouse-state" and i + 1 < len(args):
            vmouse_state = args[i + 1]
            i += 2
        else:
            sys.stderr.write("unknown arg: %s\n" % a)
            return 2

    if marker and os.path.exists(marker):
        try:
            os.remove(marker)
        except OSError:
            pass
    clear_vmouse_state(vmouse_state)

    if test_fd is not None:
        return run_loop(pid, marker, [test_fd], False, ff_file=ff_file,
                        vmouse_state=vmouse_state)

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
    log("listening on %s (F+Start quits; hold R2 ff=4x %s; vmouse %s)" % (
        ",".join(opened), "on" if ff_file else "off",
        "on (%s)" % vmouse_state if vmouse_state else "off"))
    return run_loop(pid, marker, fds, True, ff_file=ff_file,
                    vmouse_state=vmouse_state)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
