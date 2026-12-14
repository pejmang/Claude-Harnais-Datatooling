#!/usr/bin/env python3
"""Installs the /data-ai-harness command so it can be called from any folder.

The installed files are generated from this folder, which remains the only source.

    python3 tools/install_global.py              # install or update
    python3 tools/install_global.py --dry-run    # show what would be written
    python3 tools/install_global.py --uninstall  # remove the installed files

The target is $CLAUDE_CONFIG_DIR, otherwise ~/.claude. The script neither overwrites nor removes a file
it did not install or that was edited since, and it touches no Claude Code setting.
Company profiles (~/data-ai-harness-profiles) are never created or deleted by this script.
"""

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent
SKILL = "skills/data-ai-harness"
MANIFEST = SKILL + "/manifest.json"
RUNS_FOLDER = "data-ai-harness-runs"
AGENTS = {n: "data-ai-" + n for n in ("framer", "designer", "challenger", "architect", "developer", "reviewer",
                                            "market-analyst", "ux-designer")}
COPIES = ("methods/angles.md", "methods/option-format.md", "methods/challenger-calibration.md",
          "methods/product-mode.md",
          "tools/value.py", "tools/guard.py", "tools/dashboard.py", "tools/dashboard.html")
PROJECT_GUARD = ('python3 "$CLAUDE_PROJECT_DIR/tools/guard.py" --root "$CLAUDE_PROJECT_DIR" '
                 '--protect "$CLAUDE_PROJECT_DIR/.claude" --protect "$CLAUDE_PROJECT_DIR/CLAUDE.md" '
                 '--protect "$CLAUDE_PROJECT_DIR/tools"')


class InstallError(Exception):
    pass


def read(path):
    return (SOURCE / path).read_text(encoding="utf-8")


def replace(text, old, new, origin):
    """Strict replacement: fails if the source changed, rather than generating a wrong file."""
    if old not in text:
        raise InstallError("%s: expected passage not found: %r. Update tools/install_global.py." % (origin, old))
    return text.replace(old, new)


def adapt(text, base, profiles):
    """Project paths replaced by the absolute paths of the installation."""
    for name, new in AGENTS.items():
        text = text.replace("`%s`" % name, "`%s`" % new)
    text = text.replace("`methods/", "`%s/methods/" % base)
    text = text.replace("`profiles/", "`%s/" % profiles)
    text = text.replace("python3 tools/value.py", 'python3 "%s/tools/value.py"' % base)
    text = text.replace("`tools/value.py`", "`%s/tools/value.py`" % base)
    text = text.replace("runs/<", RUNS_FOLDER + "/<")
    return text


def rules(base, profiles):
    t = read("CLAUDE.md")
    for old, new in (
        ("# Data & AI harness: common rules", "# Common rules of the harness"),
        ("- Read and write only in this folder, plus the files the user points to (read-only).",
         "- Write only in `%s/` of the current folder and in the profiles `%s/`; also read the harness files "
         "in `%s/` and the files the user points to (read-only). The other files of the current folder "
         "belong to another project." % (RUNS_FOLDER, profiles, base)),
        ("- Do not modify `.claude/`, `CLAUDE.md`, `tools/` or the settings during a run.",
         "- Do not modify the harness installation, any `.claude/` or `CLAUDE.md` file, or the settings during a run."),
    ):
        t = replace(t, old, new, "CLAUDE.md")
    return adapt(t.strip(), base, profiles)


def generate(target, profiles):
    """Content of each file to install, by path relative to the target."""
    base, profiles = str(target / SKILL), str(profiles)
    common = rules(base, profiles)
    files = {}

    s = read(".claude/skills/launch/SKILL.md")
    s = replace(s, "name: launch\n", "name: data-ai-harness\n", "SKILL.md")
    s = replace(s, "Apply `CLAUDE.md`.", "Apply the common rules (end of this document).", "SKILL.md")
    files[SKILL + "/SKILL.md"] = adapt(s.strip(), base, profiles) + "\n\n" + common + "\n"

    for name, new in AGENTS.items():
        t = read(".claude/agents/%s.md" % name)
        t = replace(t, "name: %s\n" % name, "name: %s\n" % new, name)
        t = re.sub(r"^description: (.*)$", r"description: Reserved for the /data-ai-harness command. \1", t,
                   count=1, flags=re.M)
        t = replace(t, "Apply `CLAUDE.md`.", "Apply the common rules (end of this document).", name)
        t = replace(t, PROJECT_GUARD, 'python3 "%s/tools/guard.py" --root "$CLAUDE_PROJECT_DIR/%s"'
                    % (base, RUNS_FOLDER), name)
        files["agents/%s.md" % new] = adapt(t.strip(), base, profiles) + "\n\n" + common + "\n"

    for c in COPIES:
        files["%s/%s" % (SKILL, c)] = read(c)
    return files


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_manifest(target):
    p = target / MANIFEST
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def check(target, paths, known):
    """Refuses any existing file that this script did not write as it is."""
    conflicts = []
    for rel in paths:
        p = target / rel
        if p.is_symlink() or (p.exists() and digest(p.read_text(encoding="utf-8")) != known.get(rel)):
            conflicts.append(str(p))
    if conflicts:
        raise InstallError("files not installed by this script, or edited since; nothing was changed:\n  "
                           + "\n  ".join(conflicts))


def install(target, profiles, dry_run=False):
    files, known = generate(target, profiles), read_manifest(target)
    obsolete = sorted(set(known) - set(files))
    to_check = [r for r in list(files) + obsolete
                if not ((target / r).is_file() and r in files
                        and (target / r).read_text(encoding="utf-8") == files[r])]
    check(target, to_check, known)
    if not dry_run:
        for rel, text in files.items():
            p = target / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        for rel in obsolete:
            if (target / rel).exists():
                (target / rel).unlink()
        (target / MANIFEST).write_text(json.dumps({r: digest(t) for r, t in files.items()}, indent=2) + "\n",
                                       encoding="utf-8")
    return sorted(files)


def uninstall(target, dry_run=False):
    known = read_manifest(target)
    check(target, known, known)
    if not dry_run and known:
        for rel in known:
            if (target / rel).exists():
                (target / rel).unlink()
        (target / MANIFEST).unlink()
        root = target / SKILL
        for d in sorted((p for p in root.rglob("*") if p.is_dir()), reverse=True) + [root]:
            if not any(d.iterdir()):
                d.rmdir()
    return sorted(known)


def main(argv=None):
    a = argparse.ArgumentParser(description="Installs /data-ai-harness for the whole account.")
    a.add_argument("--dry-run", action="store_true")
    a.add_argument("--uninstall", action="store_true")
    o = a.parse_args(argv)
    target = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").expanduser().resolve()
    try:
        if o.uninstall:
            done, verb = uninstall(target, o.dry_run), "removed"
        else:
            done, verb = install(target, Path.home() / "data-ai-harness-profiles", o.dry_run), "written"
    except (InstallError, OSError, ValueError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 1
    for rel in done:
        print("%s%s: %s" % ("[dry run] " if o.dry_run else "", verb, target / rel))
    return 0


if __name__ == "__main__":
    sys.exit(main())
