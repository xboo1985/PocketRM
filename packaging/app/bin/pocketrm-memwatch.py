#!/usr/bin/env python3
"""PocketRM 运行期内存与 GPU shmem 采样器（P0 崩溃归因基础设施）。

用途：
  - 每 5 秒采样目标进程的 VmRSS / VmHWM / Threads 与系统
    Shmem / SUnreclaim / Unevictable / MemAvailable，写入 CSV。
  - 首次采样时保存 /proc/<pid>/maps 摘要，供 rc=139 (SIGSEGV) 现场取证。
  - 目标进程消失即自动退出，不留后台孤儿，不改变游戏行为。

设计约束：
  - 只用 Python 标准库，读 /proc 不阻塞，异常一律吞掉。
  - 不做任何 grab / ioctl / uinput 操作，绝不影响输入与渲染。
"""

import os
import sys
import time

FIELDS = ("VmRSS", "VmHWM", "VmSize", "Threads")
MEMINFO = ("Shmem", "SUnreclaim", "Unevictable", "MemAvailable", "MemTotal")


def read_proc_status(pid, proc_root="/proc"):
    out = {}
    try:
        with open(os.path.join(proc_root, "%d" % pid, "status"), "r") as f:
            for line in f:
                if ":" in line:
                    k, v = line.split(":", 1)
                    k = k.strip()
                    if k in FIELDS:
                        out[k] = v.strip().split()[0]
    except OSError:
        return None
    return out


def read_meminfo(proc_root="/proc"):
    out = {}
    try:
        with open(os.path.join(proc_root, "meminfo"), "r") as f:
            for line in f:
                if ":" in line:
                    k, v = line.split(":", 1)
                    k = k.strip()
                    if k in MEMINFO:
                        out[k] = v.strip().split()[0]
    except OSError:
        pass
    return out


def dump_maps(pid, path, proc_root="/proc"):
    if not path:
        return
    try:
        with open(os.path.join(proc_root, "%d" % pid, "maps"), "r") as src, open(path, "w") as dst:
            for i, line in enumerate(src):
                if i >= 300:
                    break
                dst.write(line)
    except OSError:
        pass


def main(argv):
    args = list(argv[1:])
    if not args or not args[0].isdigit() or len(args) < 2:
        sys.stderr.write("usage: pocketrm-memwatch.py PID CSV [--interval SEC] [--maps PATH]\n")
        return 2
    pid = int(args.pop(0))
    csv_path = args.pop(0)
    interval = 5.0
    maps_path = None
    proc_root = "/proc"
    i = 0
    while i < len(args):
        if args[i] == "--interval" and i + 1 < len(args):
            try:
                interval = max(0.1, float(args[i + 1]))
            except ValueError:
                pass
            i += 2
        elif args[i] == "--maps" and i + 1 < len(args):
            maps_path = args[i + 1]
            i += 2
        elif args[i] == "--proc-root" and i + 1 < len(args):
            proc_root = args[i + 1]
            i += 2
        else:
            i += 1

    try:
        parent = os.path.dirname(csv_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(csv_path, "w") as f:
            f.write("ts," + ",".join(FIELDS) + "," + ",".join(MEMINFO) + "\n")
            f.flush()
            dumped = False
            while True:
                st = read_proc_status(pid, proc_root)
                if st is None:
                    return 0
                if not dumped:
                    dump_maps(pid, maps_path, proc_root)
                    dumped = True
                mi = read_meminfo(proc_root)
                row = [str(int(time.time()))]
                row += [st.get(k, "") for k in FIELDS]
                row += [mi.get(k, "") for k in MEMINFO]
                f.write(",".join(row) + "\n")
                f.flush()
                deadline = time.time() + interval
                while time.time() < deadline:
                    if read_proc_status(pid, proc_root) is None:
                        return 0
                    time.sleep(min(0.5, max(0.05, deadline - time.time())))
    except OSError:
        return 0
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
