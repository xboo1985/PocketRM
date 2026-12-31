"""Helper: run shell commands on the RG DS Plus handheld with auto-reconnect."""
import sys
import time

import paramiko

HOST = '192.168.1.58'
KEY = r'C:/Users/Administrator/.ssh/id_rsa'


def connect(max_attempts=5):
    k = paramiko.RSAKey.from_private_key_file(KEY)
    last = None
    for a in range(max_attempts):
        try:
            c = paramiko.SSHClient()
            c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            c.connect(HOST, username='root', pkey=k, timeout=15, banner_timeout=30)
            return c
        except Exception as ex:  # noqa: BLE001
            last = ex
            time.sleep(5)
    raise last


def run(c, cmd, timeout=60):
    _, o, e = c.exec_command(cmd, timeout=timeout)
    out = o.read().decode('utf-8', 'replace').strip()
    err = e.read().decode('utf-8', 'replace').strip()
    return out, err


if __name__ == '__main__':
    cmd = sys.argv[1]
    t = float(sys.argv[2]) if len(sys.argv) > 2 else 60
    c = connect()
    out, err = run(c, cmd, t)
    if out:
        print(out)
    if err:
        print('ERR:', err)
