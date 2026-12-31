"""Lua 5.0 (FAF / LuaPlus) compatibility guard for the shipped mod.

Two layers, mirroring the PlatoonSquadGenerator convention (ENGINE-RULES E-41/E-42, M-6):

1. Static scan (always runs, no interpreter needed). Fails on:
   - syntax that stock Lua 5.0 rejects or that the game parses differently:
     `%`, `#`, `goto`, `//`, `!=`, `continue`, `0x` literals;
   - `^` (power in stock 5.0, silent XOR in the game's LuaPlus, E-42);
   - bare `...` expressions (`f(...)` forwarding is a PARSE error in
     stock Lua 5.0 - the v67 lobby black-screen; forward via `arg`);
   - standard-library calls absent in Lua 5.0 (`string.match`, `math.fmod`, ...).
   Comments and string literals are stripped first.

2. Full parse with a real Lua 5.0 interpreter, run only when the environment variable
   LUA50 points at a `lua` binary (build recipe: ENGINE-RULES E-41). Skipped otherwise.
"""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / "Campaign_AI_Overhaul"

FORBIDDEN_PATTERNS = [
    r"\bstring\s*\.\s*match\b",
    r"\bstring\s*\.\s*gmatch\b",
    r"\btable\s*\.\s*unpack\b",
    r"\btable\s*\.\s*pack\b",
    r"\btable\s*\.\s*maxn\b",
    r"\bmath\s*\.\s*fmod\b",
    r"\bmath\s*\.\s*huge\b",
    r"\bselect\s*\(",
    r"\bmodule\s*\(",
    r"\brawlen\s*\(",
    r"\bload\s*\(",
    r"\bgoto\b",
    r"::[A-Za-z_][A-Za-z0-9_]*::",
    r"!=",
    r"//",
    r"\bcontinue\b",
    r"0x[0-9A-Fa-f]",
    r"%",
    r"#",
    r"&",
    r"\|",
    r"<<",
    r">>",
    r"\+=|-=",
]
CARET = r"\^"


def strip_comments_and_strings(src: str) -> str:
    """Blank out comments and string literals, keeping line numbers intact."""
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == "-" and i + 1 < n and src[i + 1] == "-":
            j = i + 2
            if j < n and src[j] == "[":
                k = j + 1
                while k < n and src[k] == "=":
                    k += 1
                if k < n and src[k] == "[":
                    close = "]" + "=" * (k - j - 1) + "]"
                    end = src.find(close, k + 1)
                    end = n if end == -1 else end + len(close)
                    out.append("\n" * src[i:end].count("\n"))
                    i = end
                    continue
            end = src.find("\n", i)
            end = n if end == -1 else end
            out.append(" " * (end - i))
            i = end
            continue
        if c in ('"', "'"):
            q, j = c, i + 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == q:
                    j += 1
                    break
                if src[j] == "\n":
                    break
                j += 1
            out.append(" " * (j - i))
            i = j
            continue
        if c == "[":
            j = i + 1
            while j < n and src[j] == "=":
                j += 1
            if j < n and src[j] == "[":
                close = "]" + "=" * (j - i - 1) + "]"
                end = src.find(close, j + 1)
                end = n if end == -1 else end + len(close)
                out.append("\n" * src[i:end].count("\n"))
                i = end
                continue
        out.append(c)
        i += 1
    return "".join(out)


def _mod_files():
    return sorted(MOD.rglob("*.lua"))


def _scan(pattern):
    hits = []
    for f in _mod_files():
        clean = strip_comments_and_strings(f.read_text(errors="replace"))
        for ln, line in enumerate(clean.split("\n"), 1):
            if re.search(pattern, line):
                hits.append(f"{f.relative_to(ROOT)}:{ln}: {line.strip()[:100]}")
    return hits


def test_mod_tree_exists():
    assert MOD.is_dir(), "shipped mod folder must exist"
    assert len(_mod_files()) > 50


@pytest.mark.parametrize("pattern", FORBIDDEN_PATTERNS)
def test_no_lua50_incompatible_syntax_or_calls(pattern):
    hits = _scan(pattern)
    assert not hits, "Lua 5.0 incompatible code:\n" + "\n".join(hits)


def test_no_caret_operator_xor_trap():
    # In the game's LuaPlus, `x^2` silently computes XOR (ENGINE-RULES E-42).
    hits = _scan(CARET)
    assert not hits, "'^' is XOR in the game; use x*x or math.pow:\n" + "\n".join(hits)


VARARG_EXPR = r"\.\.\."
FUNC_PARAMS = re.compile(r"function\s*\([^)]*\)")


def test_no_vararg_expression_forwarding():
    # Lua 5.0 allows `...` ONLY in a parameter list; as an expression
    # (`stockRefreshOptions(...)`, `local f = ...`) it is a parse error
    # that kills the whole chunk before any pcall can run (v67 LobbyOptions
    # black screen). Parameter lists are blanked first; any `...` left
    # over is an expression. Forward via explicit parameters or
    # unpack(arg, 1, arg.n) - never a bare `...`.
    hits = []
    for f in _mod_files():
        clean = strip_comments_and_strings(f.read_text(errors="replace"))
        for ln, line in enumerate(clean.split("\n"), 1):
            if re.search(VARARG_EXPR, FUNC_PARAMS.sub("function()", line)):
                hits.append(f"{f.relative_to(ROOT)}:{ln}: {line.strip()[:100]}")
    assert not hits, "bare '...' expression (parse error in Lua 5.0):\n" + "\n".join(hits)


LUA50 = os.environ.get("LUA50") or shutil.which("lua50")


@pytest.mark.skipif(not LUA50, reason="set LUA50 to a stock Lua 5.0 binary to run the parse check")
def test_every_mod_file_parses_as_lua50():
    checker = (
        "local fails=0\n"
        "for i=1,table.getn(arg) do\n"
        "  local f,err=loadfile(arg[i])\n"
        "  if not f then fails=fails+1; print('FAIL '..arg[i]..' :: '..tostring(err)) end\n"
        "end\n"
        "print('parse_failures='..fails)\n"
        "if fails>0 then os.exit(1) end\n"
    )
    script = Path(os.environ.get("TMPDIR", "/tmp")) / "lua50_parse_check.lua"
    script.write_text(checker)
    files = [str(f) for f in _mod_files()]
    res = subprocess.run([LUA50, str(script), *files], capture_output=True, text=True)
    assert res.returncode == 0, res.stdout + res.stderr
