import re

KEYWORDS = frozenset(
    "export import from default function const let var return if else for while do "
    "switch case break continue await async new class extends implements interface "
    "type enum throw try catch finally typeof instanceof void delete in of as static "
    "public private protected readonly yield".split()
)
CONSTANTS = frozenset(["true", "false", "null", "undefined", "NaN", "Infinity", "this", "super"])
OPENERS = "([{"
CLOSERS = ")]}"

PATTERN = re.compile(
    r"""
      (?P<comment>//.*$)
     |(?P<string>"(?:\\.|[^"\\])*"?|'(?:\\.|[^'\\])*'?|`(?:\\.|[^`\\])*`?)
     |(?P<number>\b\d+(?:\.\d+)?\b)
     |(?P<ident>[A-Za-z_$][\w$]*)
     |(?P<op>=>|[=+\-*/%<>!&|?:^~]+)
     |(?P<punct>[()\[\]{}.,;])
    """,
    re.X,
)


def next_char(line, pos):
    while pos < len(line) and line[pos] == " ":
        pos += 1
    return line[pos] if pos < len(line) else ""


def highlight(lines):
    stack = []
    result = []
    for line in lines:
        found = [(m.lastgroup, m.start(), m.end()) for m in PATTERN.finditer(line)]
        spans = []
        for idx, (kind, s, e) in enumerate(found):
            text = line[s:e]
            prev = line[found[idx - 1][1]:found[idx - 1][2]] if idx > 0 else ""
            follow = next_char(line, e)
            if kind == "comment":
                label = "comment"
            elif kind == "string":
                label = "string"
            elif kind == "number":
                label = "number"
            elif kind == "op":
                label = "operator"
            elif kind == "punct":
                if text in OPENERS:
                    label = "bracket%d" % (len(stack) % 3)
                    stack.append(text)
                elif text in CLOSERS:
                    if stack:
                        stack.pop()
                    label = "bracket%d" % (len(stack) % 3)
                else:
                    label = "operator"
            else:
                open_parens = sum(1 for b in stack if b == "(")
                if text in KEYWORDS:
                    label = "keyword"
                elif text in CONSTANTS:
                    label = "constant"
                elif prev == "function" or follow == "(":
                    label = "function"
                elif prev == ".":
                    label = "property"
                elif follow == ".":
                    label = "variable"
                elif prev.endswith("=") or prev == ":" or prev == "return":
                    label = "value"
                elif open_parens > 0:
                    label = "param"
                else:
                    label = "variable"
            spans.append((s, e, label))
        result.append(spans)
    return result


def char_types(code, spans, overrides=None):
    types = ["plain"] * len(code)
    for s, e, label in spans:
        for i in range(s, e):
            types[i] = label
    for item in overrides or []:
        s, e, label = int(item[0]), int(item[1]), str(item[2])
        for i in range(max(s, 0), min(e, len(code))):
            types[i] = label
    return types


def token_bounds(types, code):
    starts = {}
    ends = {}
    i = 0
    n = len(code)
    while i < n:
        if code[i] == " ":
            i += 1
            continue
        j = i
        while j < n and code[j] != " " and types[j] == types[i]:
            j += 1
        for k in range(i, j):
            starts[k] = i
            ends[k] = j
        i = j
    return starts, ends
