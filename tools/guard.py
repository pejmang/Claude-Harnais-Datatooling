#!/usr/bin/env python3
"""Guard of the Data & AI harness: refuses tool calls that step outside the limits set in `CLAUDE.md`.

Wired as a PreToolUse hook on Bash, Write, Edit and NotebookEdit. Reads the call as JSON on standard
input; exit code 0 lets it through, exit code 2 with a reason on standard error refuses it.

    guard.py --root FOLDER [--root ...] [--protect PATH ...]

Writes: allowed only under a root, never under a protected path. Relative paths are resolved from the
working directory of the call.
Commands: the most common ways to send, deploy, call a cloud or install globally are refused.
This is a safety net, not a sandbox: a disguised command can get through.
"""

import argparse
import json
import os
import re
import sys

WRITE_TOOLS = ("Write", "Edit", "NotebookEdit")
VENV = re.compile(r"(^|[\s/])\.?venv/")
FORBIDDEN = (
    (r"\bgit\s+(push|remote\s+(add|set-url))\b", "push code"),
    (r"\bgh\s+(pr|release|repo|issue|api|workflow|gist|secret)\b", "act on GitHub"),
    (r"\b(ssh|scp|sftp|rsync|ftp|nc|telnet)\s", "connect to another machine"),
    (r"\b(mail|sendmail|mutt|msmtp)\s", "send a message"),
    (r"\bcurl\b.*(\s-X\s*(POST|PUT|PATCH|DELETE)|\s--request\s+(POST|PUT|PATCH|DELETE)|\s(-d|--data\S*|-F|--form\S*|-T|--upload-file)\s)",
     "send data over the network"),
    (r"\bwget\b.*--(post|method)", "send data over the network"),
    (r"\b(terraform|tofu|pulumi)\s+(apply|up|destroy|import)\b", "deploy"),
    (r"\bkubectl\s+(apply|create|delete|replace|patch|rollout|scale|set)\b", "deploy"),
    (r"\bhelm\s+(install|upgrade|uninstall|rollback)\b", "deploy"),
    (r"\bdocker\s+(push|login)\b", "publish an image"),
    (r"(^|[\s;&|(])(gcloud|gsutil|bq|aws|az|snowsql|databricks|vercel|netlify|heroku|flyctl|firebase)\s",
     "call a cloud or a company system"),
    (r"\b(npm|pnpm|yarn|twine|poetry|cargo|gem)\s+publish\b|\btwine\s+upload\b", "publish a package"),
    (r"\bsudo\s", "act as administrator"),
    (r"\b(npm|pnpm)\s+(install|i|add)\b.*\s(-g|--global)\b|\byarn\s+global\b|\bbrew\s+install\b|\bpipx\s+install\b",
     "install globally"),
)
PIP = re.compile(r"\bpip3?\s+install\b|\bpython3?\s+-m\s+pip\s+install\b")


def absolute(path, cwd):
    return os.path.realpath(os.path.join(cwd, os.path.expanduser(path)))


def inside(path, folder):
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def refuse_command(command):
    for pattern, reason in FORBIDDEN:
        if re.search(pattern, command, flags=re.S):
            return reason
    if PIP.search(command) and not VENV.search(command):
        return "install a Python package outside a virtual environment of the prototype"
    return None


def refuse_write(path, cwd, roots, protected):
    target = absolute(path, cwd)
    for p in protected:
        if inside(target, absolute(p, cwd)):
            return "write to %s, protected during a run" % p
    if not any(inside(target, absolute(r, cwd)) for r in roots):
        return "write outside the harness folders (%s)" % target
    return None


def judge(call, roots, protected):
    tool, tool_input = call.get("tool_name"), call.get("tool_input") or {}
    cwd = call.get("cwd") or os.getcwd()
    if tool == "Bash":
        return refuse_command(str(tool_input.get("command", "")))
    if tool in WRITE_TOOLS:
        path = tool_input.get("file_path") or tool_input.get("notebook_path")
        if not path:
            return "write without a file path"
        return refuse_write(str(path), cwd, roots, protected)
    return None


def main(argv=None):
    a = argparse.ArgumentParser(description="PreToolUse guard of the Data & AI harness.")
    a.add_argument("--root", action="append", required=True)
    a.add_argument("--protect", action="append", default=[])
    o = a.parse_args(argv)
    try:
        call = json.load(sys.stdin)
        if not isinstance(call, dict):
            raise ValueError("object expected")
    except ValueError as e:
        print("Harness guard: unreadable call (%s), refused to be safe." % e, file=sys.stderr)
        return 2
    reason = judge(call, o.root, o.protect)
    if reason:
        print("Refused by the Data & AI harness guard: not allowed to %s without an explicit request from the user. "
              "Do not work around it: mention it in the final report." % reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
