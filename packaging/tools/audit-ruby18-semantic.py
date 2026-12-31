#!/usr/bin/env python3
"""Audit Ruby 1.8 -> 3.1 semantic divergences in RGSS1 scripts."""
import glob, os, re, sys, collections

SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/rgss_src"
files = sorted(glob.glob(os.path.join(SRC, "*.rb")))

PATTERNS = [
    ("frozen-to_s", r"\.to_s\s*(?:<<|\.concat|\.gsub!|\.sub!|\.chomp!|\.strip!|\.replace|\.insert|\.slice!|\.upcase!|\.downcase!|\.capitalize!)", "mutating frozen Symbol#to_s"),
    ("frozen-str", r"\b(?:str|s|text|line|buf|name|word|msg)\w*\.(?:gsub!|sub!|chomp!|strip!|replace|insert|<<)\b", "in-place string mutation"),
    ("byte-index", r"\[\s*[\w@$]+\s*,\s*1\s*\]|\[\s*[\w@$]+\s*\]\s*\.?\s*(?:unpack|bytes|each_byte)", "single-byte/char indexing"),
    ("text-size", r"\b(?:str|s|text|line|word|msg|name)\w*\.(?:size|length)\b", "String#size/length (byte vs char)"),
    ("block-shadow", r"^(\s*)(\w+)\s*=\s*[^\n]+\n\1(?:\w+\.)?(?:each|times|upto|downto|step|map|collect|select|reject|find|inject)\b[^\n]*\|\s*\2\s*\|", "block param shadows outer local"),
    ("sort", r"\.sort(?:\s*!|\s*\{|\s*do|\bby\b|\s*$)", "sort stability"),
    ("rescue-else", r"^\s*else\s*$", "bare else (rescue/ensure ambiguity)"),
    ("case-class", r"\.class\s*\)|\.type\b", "class/type comparisons"),
    ("float-div", r"/\s*\d", "integer division"),
    ("rand", r"\brand\s*\(", "rand usage"),
    ("threads", r"\bThread\.new\b|\bThread\.start\b|\bThread\.critical", "Thread usage"),
    ("file-io", r"\bFile\.(?:open|read|write|exist|size|dirname|basename|mtime)\b|\bDir\.(?:glob|mkdir|entries|foreach)\b", "File/Dir I/O"),
    ("marshal", r"\bMarshal\.(?:load|dump)\b", "Marshal compatibility"),
    ("eval", r"\b(?:eval|instance_eval|class_eval|module_eval)\b", "eval compatibility"),
    ("array-to-hash", r"Hash\[|\.to_h\b", "Hash conversion"),
]

counts = collections.defaultdict(lambda: [0, []])
for f in files:
    idx = os.path.basename(f).split(".")[0]
    text = open(f, "rb").read().decode("utf-8", "replace")
    for cat, pat, desc in PATTERNS:
        ms = list(re.finditer(pat, text, re.M))
        if ms:
            counts[cat][0] += len(ms)
            if len(counts[cat][1]) < 8:
                for m in ms[:3]:
                    ln = text[:m.start()].count("\n") + 1
                    counts[cat][1].append("%s:%d %s" % (idx, ln, m.group(0).strip()[:90].replace("\n", " / ")))

for cat, pat, desc in PATTERNS:
    n, samples = counts[cat]
    print("=== %-16s %5d  %s ===" % (cat, n, desc))
    for s in samples: print("   ", s)
