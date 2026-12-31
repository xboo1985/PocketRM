#!/usr/bin/env python3
"""PocketRM QEMU 一键同步与回归验证（在本地 Windows 上运行）。

链路：本机 -> Ubuntu VM(172.20.255.197) -> QEMU guest(127.0.0.1:2222)。
执行：
  1. 同步最新 launch-game.sh / bin / patches 到 Ubuntu VM 的 QEMU 卡镜像工作目录
  2. Ubuntu VM 上用 Ruby 3.x 跑 477 脚本编译校验与全量加载仿真
  3. 同步到 QEMU guest 并校验 shell/python 语法、采样器、退出归因逻辑
  4. 可选 --soak ROUNDS SEC 在 guest 上跑无人值守压测

用法：python3 qemu-test.py [--soak 1 30] [--host 172.20.255.197]
"""

import argparse
import io
import os
import sys

try:
    import paramiko
except ImportError:
    sys.stderr.write("need paramiko\n")
    sys.exit(2)

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
APP = os.path.join(REPO, "packaging", "app")
POCKETRM = os.path.abspath(os.path.join(REPO, ".."))
VM_HOST = "172.20.255.197"
VM_USER = "ubuntu"
VM_PASS = "ubuntu"
QEMU_DIR = "/home/ubuntu/pocketrm-qemu"
GUEST_APP = "/data/store/apps/pocketrm"


def run_cmd(client, cmd, timeout=180):
    _, out, err = client.exec_command(cmd, timeout=timeout)
    out.channel.settimeout(timeout)
    try:
        o = out.read().decode("utf-8", "replace")
    except Exception:
        o = "(timeout)\n"
    try:
        e = err.read().decode("utf-8", "replace")
    except Exception:
        e = ""
    code = out.channel.recv_exit_status()
    return code, o, e


def sftp_mkdir(sftp, path):
    parts = path.strip("/").split("/")
    cur = ""
    for p in parts:
        cur += "/" + p
        try:
            sftp.stat(cur)
        except IOError:
            try:
                sftp.mkdir(cur)
            except IOError:
                pass


def sftp_put(sftp, local, remote):
    sftp_mkdir(sftp, os.path.dirname(remote))
    sftp.put(local, remote)


def build_attr_test():
    sh = open(os.path.join(APP, "launch-game.sh"), encoding="utf-8").read()
    a = sh.index("    # P0：异常退出时抓内核 OOM")
    b = sh.index("# 把引擎日志尾部收进 launcher.log")
    snippet = sh[a:b]
    return '''#!/usr/bin/env bash
dmesg(){ cat "$CASE_DIR/dmesg.log"; }
log(){ printf "%s\\n" "$*" >> "$LOG"; }
run_case(){
  NAME="$1"; RC="$2"; GPID="$3"
  SAVE="$CASE_DIR"; SESS="$SAVE/logs/session.log"; LOG="$SAVE/launcher.log"
  STATUS_FILE="$SAVE/status"; TRACE_FILE="$SAVE/logs/last-line.txt"; DUR=300
  rm -f "$LOG" "$STATUS_FILE" "$TRACE_FILE" "$SAVE/logs/dmesg-oom.txt"
  : > "$STATUS_FILE"
  if true; then
''' + snippet + '''
  printf '%-16s %s | status=%s\\n' "$NAME" "$(grep '^退出码' "$LOG" | tail -n1)" "$(tr '\\n' ';' < "$STATUS_FILE")"
}
CASE_DIR=/tmp/pocketrm-attr-case
mkdir -p "$CASE_DIR/logs"
printf 'normal engine log\\n' > "$CASE_DIR/logs/session.log"
printf '[ 300.1] Out of memory: Killed process 4242 (mkxp-z) total-vm:937316kB\\n' > "$CASE_DIR/dmesg.log"
printf '12:48:00 272:  人物跟随:370 (NoMethodError): undefined method type\\n' > "$CASE_DIR/logs/last-line.txt"
run_case "OOM_137" 137 4242
printf '[ 100.1] Out of memory: Killed process 9999 (other)\\n' > "$CASE_DIR/dmesg.log"
run_case "MENU_137" 137 4242
printf '' > "$CASE_DIR/dmesg.log"
run_case "SIGSEGV_139" 139 4242
printf '272: 人物跟随:370: undefined method type for nil (NoMethodError)\\n' > "$CASE_DIR/logs/session.log"
run_case "RUBY_1" 0 4242
printf 'normal\\n' > "$CASE_DIR/logs/session.log"
run_case "USR1_138" 138 4242
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=VM_HOST)
    ap.add_argument("--soak", nargs=2, metavar=("ROUNDS", "SECONDS"))
    args = ap.parse_args()

    vm = paramiko.SSHClient()
    vm.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    print("[1/5] connecting Ubuntu VM %s ..." % args.host)
    vm.connect(args.host, username=VM_USER, password=VM_PASS, timeout=15)
    key_txt = run_cmd(vm, "cat /home/ubuntu/qemu-diag-key")[1]
    pkey = None
    for cls in (paramiko.Ed25519Key, paramiko.RSAKey, paramiko.ECDSAKey):
        try:
            pkey = cls.from_private_key(io.StringIO(key_txt))
            break
        except Exception:
            continue
    chan = vm.get_transport().open_channel("direct-tcpip", ("127.0.0.1", 2222), ("127.0.0.1", 0))
    g = paramiko.SSHClient()
    g.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    g.connect("127.0.0.1", port=2222, username="root", pkey=pkey, sock=chan, timeout=20)
    print("      VM + QEMU guest connected")

    # 同步到 Ubuntu VM 的 QEMU 镜像工作目录（同时供 Ruby 编译/仿真与 guest 推送）
    print("[2/5] syncing files to VM ...")
    sftp = vm.open_sftp()
    host_app = QEMU_DIR + "/data/store/apps/pocketrm"
    sftp_put(sftp, os.path.join(APP, "launch-game.sh"), host_app + "/launch-game.sh")
    for sub in ("bin", "patches"):
        for fn in sorted(os.listdir(os.path.join(APP, sub))):
            fp = os.path.join(APP, sub, fn)
            if os.path.isfile(fp) and ".bak" not in fn:
                sftp_put(sftp, fp, "%s/%s/%s" % (host_app, sub, fn))
                if sub == "patches":
                    sftp_put(sftp, fp, QEMU_DIR + "/stage/patches/" + fn)
    for fn in ("compat-check.rb", "compat-sim/simulate.rb", "compat-sim/sim_stubs.rb"):
        fp = os.path.join(POCKETRM, fn)
        if os.path.isfile(fp):
            sftp_put(sftp, fp, QEMU_DIR + "/" + fn)
    attr_test = "/tmp/pocketrm-attr-test.sh"
    with open(attr_test, "w", encoding="utf-8", newline="\n") as f:
        f.write(build_attr_test().replace("\r\n", "\n"))
    sftp_put(sftp, attr_test, QEMU_DIR + "/attr-test.sh")
    sftp.close()

    # Ruby 3.x 编译与全量加载仿真
    print("[3/5] Ruby compile + load simulation on VM ...")
    for label, cmd in [
        ("compile", "cd %s && ruby compat-check.rb %s/stage/Scripts.rxdata %s/patches 2>&1 | tail -n 8" % (QEMU_DIR, QEMU_DIR, host_app)),
        ("simulate", "cd %s && ruby compat-sim/simulate.rb 2>&1 | tail -n 12" % QEMU_DIR),
    ]:
        code, o, e = run_cmd(vm, cmd, timeout=300)
        print("      %s rc=%d\n%s" % (label, code, (o + e).strip()))

    # 推送到 QEMU guest 并运行验证
    print("[4/5] syncing to QEMU guest + local checks ...")
    gsftp = g.open_sftp()
    sftp_mkdir(gsftp, GUEST_APP)
    sftp_put(gsftp, os.path.join(APP, "launch-game.sh"), GUEST_APP + "/launch-game.sh")
    for sub in ("bin", "patches"):
        for fn in sorted(os.listdir(os.path.join(APP, sub))):
            fp = os.path.join(APP, sub, fn)
            if os.path.isfile(fp) and ".bak" not in fn:
                sftp_put(gsftp, fp, "%s/%s/%s" % (GUEST_APP, sub, fn))
    sftp_put(gsftp, attr_test, "/tmp/pocketrm-attr-test.sh")
    sftp_put(gsftp, os.path.join(REPO, "packaging", "tools", "soak-test.sh"), "/tmp/pocketrm-soak-test.sh")
    gsftp.close()
    checks = [
        ("syntax", "cd %s && bash -n launch-game.sh && python3 -m py_compile bin/pocketrm-memwatch.py bin/pocketrm-hotkeys.py && echo SYNTAX_OK && ls patches/*.rb | wc -l" % GUEST_APP),
        ("memwatch", "sh -c 'sleep 2 & P=$!; python3 %s/bin/pocketrm-memwatch.py $P /tmp/pocketrm-mw.csv --interval 0.3 --maps /tmp/pocketrm-mw.maps && head -n 3 /tmp/pocketrm-mw.csv && ls -l /tmp/pocketrm-mw.maps'" % GUEST_APP),
        ("attr", "bash /tmp/pocketrm-attr-test.sh"),
    ]
    for label, cmd in checks:
        code, o, e = run_cmd(g, cmd, timeout=120)
        print("      %s rc=%d\n%s" % (label, code, (o + e).strip()))

    if args.soak:
        rounds, sec = args.soak
        print("[5/5] guest soak test: %s rounds x %ss ..." % (rounds, sec))
        code, o, e = run_cmd(g, "bash /tmp/pocketrm-soak-test.sh %s %s" % (rounds, sec), timeout=60 + (int(rounds) + 1) * (int(sec) + 20))
        print((o + e).strip())
    else:
        print("[5/5] skipped soak (use --soak ROUNDS SEC)")

    vm.close()
    g.close()
    print("QEMU REGRESSION DONE")


if __name__ == "__main__":
    main()
