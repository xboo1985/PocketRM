#!/usr/bin/env python3
"""Deep audit: distinguish real Ruby 1.8 removed APIs from same-named custom methods."""
import glob, os, re, sys, collections

SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/rgss_src"
files = sorted(glob.glob(os.path.join(SRC, "*.rb")))

# Candidate receivers that are likely strings in XP scripts
STR_RECV = re.compile(
    r"\b(?:str|s|line|lines|text|txt|buf|buffer|data|content|contents|"
    r"name|word|msg|message|path|file|filename|fname|key|val|value|"
    r"tmp|temp|result|res|word|ch|char|code|c|t|l|b|r)\s*(\.each\b)", re.I
)
METHODS_STR = re.compile(r"\.methods\b")
CONST_DEFINED = re.compile(r"\.const_defined\?\b")
SIZE_USE = re.compile(r"\.(?:size|length)\b")
EACH_ALL = re.compile(r"\.each\b")

def context(lines, i, rad=1):
    lo = max(0, i - rad); hi = min(len(lines), i + rad + 1)
    return " | ".join(lines[j].strip()[:110] for j in range(lo, hi))

hits_each = []
hits_methods = []
hits_const = []
removed_api = collections.defaultdict(list)
assign_str = re.compile(r"\b(str|s|line|text|txt|buf|data|content|name|word|msg|path|file|filename|key|val|tmp|result|ch|char|code)\s*=\s*(?:[^#\n]*?)(?:\.to_s|[\"'`]|String\.new|gets|read|File\.|IO\.)")

for f in files:
    idx = os.path.basename(f).split(".")[0]
    raw = open(f, "rb").read().decode("utf-8", "replace")
    lines = raw.splitlines()
    str_vars = set()
    for ln in lines:
        m = assign_str.search(ln)
        if m: str_vars.add(m.group(1))
    for i, ln in enumerate(lines):
        code = ln.split("#")[0]
        # Generic removed APIs
        for pat, label in [
            (r"\.to_a\b", "Object#to_a"),
            (r"\.choice\b", "Array#choice"),
            (r"\.taint\b|\.untaint\b|\.tainted\?", "Object#taint"),
            (r"File\.exists\?|Dir\.exists\?", "File/Dir.exists?"),
            (r"URI\.escape|CGI\.escape", "URI.escape"),
            (r"Hash#index|@\w+\.index\b", ".index on hash?"),
            (r"\.each_char\b|\.each_byte\b|\.each_line\b", "String iterator"),
            (r"\.chr\b", "Integer#chr"),
            (r"\.unpack\b|\.pack\b", "pack/unpack"),
            (r"\.force_encoding\b|\.encode\b", "encoding calls"),
            (r"\$KCODE|Object\.const_get|Module\.const_get", "const/kcode"),
            (r"\.instance_variable_get|\.instance_variable_set", "ivar reflection"),
            (r"\.singleton_methods\b|\.private_methods\b|\.protected_methods\b|\.public_methods\b", "methods reflection"),
        ]:
            if re.search(pat, code):
                removed_api[label].append("%s:%d %s" % (idx, i + 1, code.strip()[:100]))
        # .each with string-ish receiver
        for m in EACH_ALL.finditer(code):
            pre = code[max(0, m.start() - 80):m.start()]
            rm = re.search(r"([\w@$]+)\s*$", pre)
            recv = rm.group(1) if rm else ""
            if recv in str_vars or STR_RECV.search(pre + m.group(0)):
                hits_each.append("%s:%d recv=%s | %s" % (idx, i + 1, recv, code.strip()[:130]))
        if METHODS_STR.search(code):
            hits_methods.append("%s:%d %s" % (idx, i + 1, context(lines, i)))
        if CONST_DEFINED.search(code):
            hits_const.append("%s:%d %s" % (idx, i + 1, context(lines, i)))

print("=== .each on string-like receiver: %d ===" % len(hits_each))
for h in hits_each[:120]: print(" ", h)
print()
print("=== .methods calls: %d ===" % len(hits_methods))
for h in hits_methods[:60]: print(" ", h)
print()
print("=== .const_defined? calls: %d ===" % len(hits_const))
for h in hits_const[:40]: print(" ", h)
print()
for label in sorted(removed_api):
    v = removed_api[label]
    print("=== %s: %d ===" % (label, len(v)))
    for h in v[:15]: print(" ", h)
