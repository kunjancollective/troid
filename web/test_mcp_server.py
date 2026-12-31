#!/usr/bin/env python3
"""troid's MCP server starts and answers with the mcp package a person gets today, and with its 1.x.

  python web/test_mcp_server.py        # needs the network: it installs the package from PyPI into a throwaway folder

web/test_fee_parity.js calls the server's functions with a stand-in for the package, so it can't notice that the real one no
longer loads: mcp 2.0 gave the server class another name, and from then until 2026-12-29 the server stopped at once for anyone
who followed mcp/README.md, telling them to install what they had just installed.

So this starts mcp/server.py as a client does, in a new environment, and does what the server says it needs, which must be what
the README says to install. Then it talks to it over stdio in plain JSON-RPC (none of the package's own code on this side): the
tools it lists, and each one's answer, which must be what calling the function gives. Then the same with 1.x, and with a version
the server can't use: what it says, and that doing as it says mends it.

It takes the newest version on purpose. If it fails on a pull request that doesn't touch mcp/, the package changed, not that
pull request: the server is broken for everyone who installs it today. Unless what failed is "the package installs": then PyPI,
the network or pip did, and it says nothing about the server.
"""
import faulthandler
import inspect
import importlib.util
import json
import os
import queue
import re
import shlex
import subprocess
import sys
import tempfile
import threading
import time
import types
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "mcp" / "server.py"
README = (ROOT / "mcp" / "README.md").read_text(encoding="utf-8")
fails, n = [], 0


def ok(name, cond, info=""):
    global n
    n += 1
    if not cond:
        fails.append(name)
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  {str(info)[:900]}"))


def functions():
    """mcp/server.py's own functions, called with no server between: a stand-in for the package, 1.x's name for the class."""
    class Stand:
        def __init__(self, *a, **k): self.names = []
        def tool(self, *a, **k): return lambda f: (self.names.append(f.__name__), f)[1]
        def resource(self, *a, **k): return lambda f: f
        def prompt(self, *a, **k): return lambda f: f
        def run(self, *a, **k): pass
    kept = {k: v for k, v in sys.modules.items() if k == "mcp" or k.startswith("mcp.")}
    for k in kept:
        del sys.modules[k]
    a, b, c = (types.ModuleType(x) for x in ("mcp", "mcp.server", "mcp.server.fastmcp"))
    c.FastMCP = Stand
    sys.modules.update({"mcp": a, "mcp.server": b, "mcp.server.fastmcp": c})
    spec = importlib.util.spec_from_file_location("troid_mcp_server", SERVER)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    for k in ("mcp", "mcp.server", "mcp.server.fastmcp"):
        del sys.modules[k]
    sys.modules.update(kept)
    return m


faulthandler.dump_traceback_later(60, exit=True)      # a server that hangs while it is loaded ends the test here, and shows where
try:
    S = functions()
except SystemExit as e:
    sys.exit(f"FAIL mcp/server.py loads with a stand-in for 1.x's class: it stopped, saying {e}")
faulthandler.cancel_dump_traceback_later()
TOOLS, NEEDS = S.mcp.names, getattr(S, "NEEDS", "(the server names no package)")

# every tool, with what a client would send it: each of its inputs at least once, and decimals where it takes them
P = {"quota": 100000.5, "equity": 97700.25, "day_start_balance": 98000.75}
CALLS = [
    ("list_profiles", {}),
    ("check_budget", P), ("check_budget", {**P, "profile": "instant"}), ("check_budget", {**P, "profile": "none such"}),
    ("size_trade", {**P, "side": "long", "entry": 60000.5, "stop": 59400.25, "target_r": 2.5}),
    ("size_trade", {**P, "side": "short", "entry": 60000, "stop": 60600, "target": 58000.5, "risk_pct_of_balance": 0.25, "leverage": 1.5, "margin_mode": "isolated", "profile": "trader_2step"}),
    ("size_trade", {**P, "side": "long", "entry": 60000, "stop": 60600}),
    ("check_compliance", {}),
    ("check_compliance", {"hold_days": 12.5, "open_trades": 6, "uses_third_party_strategy": True, "accounts_at_this_level": 2, "closed_trades_this_stage": 1}),
    ("check_compliance", {"open_trades": 4, "margin_pct_of_capital": 20.5, "total_margin_pct_of_capital": 62.5, "trading_days_so_far": 3, "profile": "instant", "symbol": "PEPEUSDT", "hold_days": 8}),
    ("asset_class", {"symbol": "BTCUSDT"}), ("asset_class", {"symbol": "XAUUSD"}),
    ("asset_cost", {"price": 60000, "atr": 900}), ("asset_cost", {"price": 60000.5, "atr": 900.25, "atr_multiple": 1.25, "risk": 250.5, "side": "short", "leverage": 1.5}),
    *[("explain_rule", {"topic": t}) for t in re.search(r"topics: ([\w,\s]+?)\n\s*\n", inspect.getdoc(S.explain_rule) + "\n\n")[1].replace(",", " ").split()],
    ("explain_rule", {"topic": "none such"}),
]

# the server with one more tool, which always fails
FAILS = """import importlib.util, sys
spec = importlib.util.spec_from_file_location("server", sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
@m.mcp.tool()
def fails() -> dict:
    raise ValueError("what went wrong")
m.mcp.run()
"""

# unbuffered: whatever is printed on stdout reaches the client at once, instead of in the middle of a long session
ENV = {**{k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}, "PYTHONUNBUFFERED": "1"}
HELLO = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "troid-test", "version": "1"}}


def away(python):
    """The folder it is started in: a client doesn't start it in the repository."""
    return Path(python).parent.parent


class Talk:
    """A client: starts the server with this Python and speaks JSON-RPC over its stdin and stdout."""
    def __init__(self, python, *what):
        self.p = subprocess.Popen([str(python), *(what or [str(SERVER)])], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", env=ENV, cwd=away(python))
        self.q, self.err, self.id = queue.Queue(), [], 0
        threading.Thread(target=self._out, daemon=True).start()
        self.log = threading.Thread(target=lambda: self.err.extend(self.p.stderr), daemon=True)
        self.log.start()

    def _out(self):
        for line in self.p.stdout:
            self.q.put(line)
        self.q.put(None)

    def say(self, method, params=None, id_=None):
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", **({"id": id_} if id_ is not None else {}), "method": method, **({"params": params} if params is not None else {})}) + "\n")
        self.p.stdin.flush()

    def ask(self, method, params):
        self.id += 1
        try:
            self.say(method, params, self.id)
        except BrokenPipeError:
            pass                                      # it has stopped: what it said is on stderr
        until = time.monotonic() + 60
        while True:
            try:
                line = self.q.get(timeout=max(0, until - time.monotonic()))
            except queue.Empty:
                raise RuntimeError(f"no answer to {method} {json.dumps(params)[:200]} in 60 s: {''.join(self.err)[-600:].strip()}") from None
            if line is None:
                self.p.wait(timeout=20)
                self.log.join(timeout=20)
                raise RuntimeError(f"the server stopped (exit {self.p.returncode}): {''.join(self.err)[-600:].strip()}")
            try:
                o = json.loads(line)
            except ValueError:
                o = None
            if not isinstance(o, dict):
                raise RuntimeError(f"it wrote this on stdout, which breaks a client: {line[:200]!r}")
            if o.get("id") == self.id:
                return o

    def end(self):
        self.p.stdin.close()
        return self.p.wait(timeout=30)

    def stop(self):
        """Whatever went before: nothing of it is left running, or writing where the folder is about to be removed."""
        self.p.kill()
        self.p.wait(timeout=30)


def answer(o):
    """(the value the client gets, whether it is an error)"""
    if "error" in o:
        return o["error"].get("message"), True
    text = "".join(c.get("text", "") for c in o["result"]["content"])
    if o["result"].get("isError"):
        return text, True
    try:
        return json.loads(text), False
    except ValueError:
        return text, False


def environment(folder):
    """An environment with Python and pip, and nothing else."""
    venv.create(folder, with_pip=True, symlinks=os.name != "nt")
    return folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def install(python, command):
    """Runs a pip command, and returns the version of mcp that Python then has."""
    r = subprocess.run(command, capture_output=True, text=True, timeout=600, env={**ENV, "PIP_DISABLE_PIP_VERSION_CHECK": "1"})
    if r.returncode:
        raise RuntimeError(f"{' '.join(command)}: {(r.stderr or r.stdout)[-600:]}")
    v = subprocess.run([str(python), "-c", "from importlib.metadata import version; print(version('mcp'))"], capture_output=True, text=True, timeout=60, env=ENV)
    return v.stdout.strip()


def words(line):
    """What a shell makes of a command: with no quotes round it, mcp[cli]<3 reads a file named 3."""
    x = shlex.shlex(line, posix=True, punctuation_chars=True)
    x.whitespace_split = True
    return list(x)


def told(said):
    """The command in the server's own words."""
    m = re.search(r"^  (\S.* -m pip install .+)$", said, re.M)
    return words(m[1]) if m else []


def check_server(python, name):
    t = Talk(python)
    try:
        i = t.ask("initialize", HELLO)
        ok(f"{name}: the server starts and names itself", i["result"]["serverInfo"]["name"] == "troid", i)
        t.say("notifications/initialized")
        tools = {x["name"]: x for x in t.ask("tools/list", {})["result"]["tools"]}
        ok(f"{name}: it lists its {len(TOOLS)} tools", sorted(tools) == sorted(TOOLS), sorted(tools))
        wrong = []
        for k in TOOLS:
            sig, sch = inspect.signature(getattr(S, k)).parameters, (tools.get(k) or {}).get("inputSchema") or {}
            if set(sch.get("properties") or {}) != set(sig) or set(sch.get("required") or []) != {p for p, v in sig.items() if v.default is v.empty} or not (tools.get(k) or {}).get("description", "").strip():
                wrong.append((k, sch))
        ok(f"{name}: each tool with its description, its inputs, and which of them it can't do without", not wrong, wrong)
        wrong = []
        for k, a in CALLS:
            said, bad = answer(t.ask("tools/call", {"name": k, "arguments": a}))
            want = json.loads(json.dumps(getattr(S, k)(**a)))
            if bad or said != want:
                wrong.append((k, a, said))
        ok(f"{name}: {len(CALLS)} calls, each answered with what the function gives", not wrong, wrong[:2])
        said, bad = answer(t.ask("tools/call", {"name": "check_compliance", "arguments": {"hold_days": "12 days"}}))
        again = answer(t.ask("tools/call", {"name": "check_compliance", "arguments": {}}))
        ok(f"{name}: a figure it can't read is refused, by name, and the next call is answered", bad and "hold_days" in said and not again[1] and again[0].get("clear") is True, (said, again))
        code = t.end()
        ok(f"{name}: it ends when the client leaves", code == 0, (f"exit {code}", t.err[-3:]))
    except Exception as e:                            # noqa: BLE001  (the server stopped, or never answered)
        ok(f"{name}: the server starts, lists its tools and answers", False, f"{type(e).__name__}: {e}")
    finally:
        t.stop()
    t = Talk(python, "-c", FAILS, str(SERVER))
    try:
        t.ask("initialize", HELLO)
        t.say("notifications/initialized")
        said, bad = answer(t.ask("tools/call", {"name": "fails", "arguments": {}}))
        ok(f"{name}: a call that fails says why", bad and "what went wrong" in said, (said, bad))
    except Exception as e:                            # noqa: BLE001
        ok(f"{name}: a call that fails says why", False, f"{type(e).__name__}: {e}")
    finally:
        t.stop()


def stopped(python, extra=None):
    """How the server ends when it can't start: (exit code, what it says)."""
    r = subprocess.run([str(python), str(SERVER)], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60, cwd=away(python), env={**ENV, **({"PYTHONPATH": str(extra)} if extra else {})})
    return r.returncode, r.stderr.strip()


def fake(folder, version, files):
    """A package named mcp, of that version, holding those files; with the list of them pip needs to take it out again."""
    info = f"mcp-{version}.dist-info"
    all_ = {"mcp/__init__.py": "", "mcp/server/__init__.py": "", f"{info}/METADATA": f"Metadata-Version: 2.1\nName: mcp\nVersion: {version}\n", f"{info}/INSTALLER": "pip\n", **files}
    for path, text in {**all_, f"{info}/RECORD": "".join(f"{p},,\n" for p in [*all_, f"{info}/RECORD"])}.items():
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_text(text, encoding="utf-8")
    return folder


missing = [k for k in TOOLS if k not in {c for c, _ in CALLS}]
ok(f"every tool has a call here ({len(TOOLS)} tools)", TOOLS and not missing, missing)
unsent = [(k, p) for k in TOOLS for p, v in inspect.signature(getattr(S, k)).parameters.items()
          if not any(c == k and p in a and (v.annotation != "float" or a[p] % 1) for c, a in CALLS)]
ok("  and each of its inputs is sent, a decimal as a decimal", not unsent, unsent)
line = re.findall(r"^python3 -m pip install (.+)$", README, re.M)
ok("mcp/README.md gives one install command, for the package and versions the server's own words name",
   len(line) == 1 and words(line[0]) == [NEEDS] and f"python3 -m pip install {line[0]} " in SERVER.read_text(encoding="utf-8").split('"""')[1], (line, NEEDS))

with tempfile.TemporaryDirectory(prefix="troid-mcp-") as tmp:
    tmp = Path(tmp).resolve()
    try:
        python = environment(tmp / "new")
        code, said = stopped(python)
        ok("without the package it stops, says which Python lacks it, and gives that Python's own command to install what the README says",
           code == 1 and "doesn't have it" in said and f"({python})" in said and "is installed" not in said and told(said) == [str(python), "-m", "pip", "install", NEEDS], (code, said))
        check_server(python, f"after that command (mcp {install(python, told(said))})")
        one = environment(tmp / "one")
        check_server(one, f"with 1.x (mcp {install(one, [str(one), '-m', 'pip', 'install', 'mcp[cli]<2'])})")

        # a version it doesn't know, in place of the one just installed, which still carries what 2.x says of 1.x's name
        site = next(p for p in (tmp / "new").rglob("site-packages") if (p / "mcp").is_dir())
        subprocess.run([str(python), "-m", "pip", "uninstall", "--yes", "--quiet", "mcp"], check=True, capture_output=True, timeout=120, env=ENV)
        fake(site, "3.0.0", {"mcp/server/fastmcp.py": "raise ModuleNotFoundError(\"No module named 'mcp.server.fastmcp'. This is mcp 2.x: pin 'mcp<2'\", name='mcp.server.fastmcp')\n"})
        code, said = stopped(python)
        ok("with a version it doesn't know it stops, names it and the Python it is in, and says which versions it needs",
           code == 1 and said.startswith(f"mcp 3.0.0 is installed in {python}, ") and "needs mcp 1.2 or later, below 3" in said and "doesn't have it" not in said and "This is mcp 2.x" not in said, (code, said))
        now = install(python, told(said))
        t = Talk(python)
        try:
            ok(f"  and the command it gives puts one it can use in its place (mcp {now})", "result" in t.ask("initialize", HELLO) and t.end() == 0, t.err[-3:])
        finally:
            t.stop()

        broken = "raise ImportError(\"cannot import name 'gone' from 'pydantic'\")\n"
        for version, path in (("1.18.0", "mcp/server/fastmcp/__init__.py"), ("2.4.1", "mcp/server/mcpserver/__init__.py")):
            code, said = stopped(python, fake(tmp / f"b{version}", version, {path: broken}))
            ok(f"with a {version[0]}.x that can't be loaded it stops, and gives the reason rather than the name of the other version's module",
               code == 1 and said.startswith(f"mcp {version} is installed") and "cannot import name 'gone' from 'pydantic'" in said and "No module named" not in said and told(said)[-1:] == [NEEDS], (code, said))
        (tmp / "own").mkdir()
        (tmp / "own" / "mcp.py").write_text("", encoding="utf-8")
        code, said = stopped(python, tmp / "own")
        ok("with a file of the person's own named mcp in the way, it says where that is", code == 1 and f"(loaded from {tmp / 'own' / 'mcp.py'})" in said, (code, said))
    except Exception as e:                            # noqa: BLE001
        ok("the environments are made and the package installs", False, f"{type(e).__name__}: {e}")

if hasattr(S, "_cannot_start"):
    S.sys, kept = types.SimpleNamespace(executable="/usr/bin/python3", version_info=(3, 9, 6), modules={}), S.sys
    said = S._cannot_start(None, None)
    given = {}
    for path in (r"C:\Users\Ana\AppData\Local\Programs\Python\Python313\python.exe", r"C:\Program Files\Python313\python.exe", "/opt/a (b)/python3"):
        S.sys = types.SimpleNamespace(executable=path, version_info=(3, 13, 0), modules={})
        given[path] = [x for x in S._cannot_start(None, None).splitlines() if " -m pip install " in x][-1:]
    S.sys = kept
    ok("the command starts with the path as it is, which PowerShell needs, and in quotes only where the path has a space or a bracket",
       all(line and line[0].startswith(f"  {path} -m" if " " not in path else f'  "{path}" -m') for path, line in given.items()), given)
    ok("on a Python too old for the package it says so, and gives no command that can't work there", "Python 3.10 or later" in said and "started with Python 3.9 (/usr/bin/python3)" in said and not told(said), said)

print(f"\nRESULT: {len(fails)} failed ({n} checks)" + (f"; FAILED: {fails}" if fails else ""))
sys.exit(1 if fails else 0)
