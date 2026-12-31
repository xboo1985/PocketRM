#!/usr/bin/env python3
"""Static audit of RGSS1 scripts for Ruby 1.8 -> MRI 3.x compatibility risks."""
import glob, os, re, sys, collections

SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/rgss_src"
files = sorted(glob.glob(os.path.join(SRC, "*.rb")))

# (category, regex, description)
PATTERNS = [
    ("API-removed", r"\.each\s*(?:\{|do\b)", "String#each (removed in 1.9; line iterator)"),
    ("API-removed", r"\b(?:str|s|line|text|buf|data|content|buf2)\w*\.to_a\b", "String#to_a (removed in 1.9)"),
    ("API-removed", r"\.choice\b", "Array#choice (removed in 1.9, use sample)"),
    ("API-removed", r"\bhash\w*\.index\b|\$data_\w+\.index\b", "Hash#index (removed in 1.9, use key)"),
    ("API-removed", r"\.(?:taint|untaint|tainted\?)\b", "Object#taint family (no-op in 3.x, removed in 3.2)"),
    ("API-removed", r"\.(?:id|type)\b", "Object#id / Object#type (removed in 1.9)"),
    ("API-removed", r"Thread\.critical\s*=", "Thread.critical= (removed in 1.9)"),
    ("API-removed", r"\b(?:URI|CGI)\.escape\b", "URI.escape (removed in 3.0)"),
    ("API-removed", r"\$KCODE\b", "$KCODE (obsolete since 1.9)"),
    ("API-removed", r"\.gsub!\s*\([^)]*\\[0-9]", "gsub with 1.8 backreference semantics"),
    ("API-changed", r"\b(?:File|Dir)\.exists\?\b", "File/Dir.exists? deprecated (removed in 3.2)"),
    ("API-changed", r"\bFixnum\b|\bBignum\b", "Fixnum/Bignum constants (unified Integer in 2.4)"),
    ("API-changed", r"\bString\.new\b", "String#new encoding differences"),
    ("API-changed", r"\.(?:capitalize|downcase|upcase)\b", "String case folding encoding differences"),
    ("SYNTAX", r"^\s*else\s*$", "bare else in rescue (Ruby 1.8 only)"),
    ("SYNTAX", r"^\s*=begin\b", "=begin block comment"),
    ("SYNTAX", r"\breturn\b[^\n]*\b(?:define_method|proc|lambda)\b", "return in define_method/proc"),
    ("SYNTAX", r"\bdef\s+\w+\s*\([^)]*=[^)]*,\s*\w+", "optional arg before required"),
    ("ENCODING", r"[^\x00-\x7f]", "non-ASCII byte (encoding sensitive)"),
    ("ENCODING", r"\\x[0-9a-fA-F]{2}", "hex byte escape"),
    ("ENCODING", r"\[[0-9,\s]+\]\.pack\s*\(\s*[\"']C\*", "pack('C*') byte array"),
    ("SEMANTIC", r"\.sort(?:\s|\.|!|\{|\bby\b)", "sort stability changed in 1.9"),
    ("SEMANTIC", r"\bfor\s+\w+\s+in\s+", "for/in loop (scope of block var differs)"),
    ("SEMANTIC", r"\.downto\b|\.upto\b|\.times\b|\.step\b", "Integer iteration"),
    ("SEMANTIC", r"\b(?:load|require|require_relative)\b", "load/require path semantics"),
    ("SEMANTIC", r"\b(?:eval|instance_eval|class_eval|module_eval)\b", "eval semantics"),
    ("SEMANTIC", r"\bObject\.const_get\b|\.const_missing\b", "const lookup"),
    ("SEMANTIC", r"\[\s*[^\]]*\.\.\s*[^\]]*\]|\b\.\.\b", "Range / flip-flop semantics"),
    ("SEMANTIC", r"\b(?:GC|Thread|ObjectSpace)\b", "GC / Thread / ObjectSpace"),
    ("RGSS", r"^\s*class\s+<<\s+(?:Graphics|Input|Audio|RPG|Bitmap|Sprite)\b", "toplevel singleton class"),
    ("RGSS", r"^\s*@@\w+", "toplevel class variable"),
    ("RGSS", r"\bWin32API\b|\bDLL\b|\bGetModuleHandle\b|\bexit\b", "Windows-only API"),
]

counts = collections.defaultdict(lambda: [0, []])  # desc -> [hits, scripts]
enc = collections.Counter()
crlf_files = []
size_total = 0
line_total = 0
for f in files:
    idx = os.path.basename(f).split(".")[0]
    b = open(f, "rb").read()
    size_total += len(b)
    try:
        b.decode("utf-8"); enc["utf-8"] += 1
    except UnicodeDecodeError:
        try:
            b.decode("gbk"); enc["gbk"] += 1
        except UnicodeDecodeError:
            enc["invalid-utf8-and-gbk"] += 1
    if b"\r\n" in b:
        crlf_files.append(idx)
    line_total += b.count(b"\n") + 1
    text = b.decode("utf-8", "replace")
    for cat, pat, desc in PATTERNS:
        ms = re.findall(pat, text, re.M)
        if ms:
            counts[(cat, desc)][0] += len(ms)
            if len(counts[(cat, desc)][1]) < 12:
                counts[(cat, desc)][1].append("%s(%d)" % (idx, len(ms)))

print("=== OVERVIEW ===")
print("files=%d lines=%d bytes=%d enc=%s crlf=%d" % (len(files), line_total, size_total, dict(enc), len(crlf_files)))
print("crlf_scripts=%s" % ",".join(crlf_files[:30]))
print()
for cat in ("API-removed", "API-changed", "SYNTAX", "ENCODING", "SEMANTIC", "RGSS"):
    print("=== %s ===" % cat)
    rows = [(k[1], v[0], v[1]) for k, v in counts.items() if k[0] == cat]
    for desc, n, sc in sorted(rows, key=lambda r: -r[1]):
        if n == 0: continue
        print("%5d  %-62s %s" % (n, desc, " ".join(sc)))
    print()
