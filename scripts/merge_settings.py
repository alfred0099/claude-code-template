#!/usr/bin/env python3
"""Merge the template's .claude/settings.json into a project's, instead of replacing it.

    python3 merge_settings.py TEMPLATE_SETTINGS PROJECT_SETTINGS

Adds what the template needs and keeps everything the project has:
  - hooks: each template hook group is added unless the project already runs the same command
    for that event
  - permissions.deny and permissions.ask: template rules are added, the project's are kept
  - $schema: set if missing
Everything else (permissions.allow, enabledPlugins, env, model, ...) is left alone.
Running it twice changes nothing. A project file that isn't valid JSON is not touched.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def commands(groups: list) -> set[str]:
    return {
        h.get("command", "")
        for g in groups
        if isinstance(g, dict)
        for h in g.get("hooks", [])
        if isinstance(h, dict)
    }


def merge(template: dict, project: dict) -> dict:
    out = json.loads(json.dumps(project))
    if "$schema" in template:
        out.setdefault("$schema", template["$schema"])

    tperm = template.get("permissions") or {}
    if tperm:
        perm = out.setdefault("permissions", {})
        for key in ("deny", "ask"):
            rules = perm.get(key) if isinstance(perm.get(key), list) else []
            rules += [r for r in tperm.get(key, []) if r not in rules]
            if rules:
                perm[key] = rules

    thooks = template.get("hooks") or {}
    if thooks:
        hooks = out.setdefault("hooks", {})
        for event, groups in thooks.items():
            existing = hooks.get(event) if isinstance(hooks.get(event), list) else []
            have = commands(existing)
            for g in groups:
                if commands([g]) - have:
                    existing.append(g)
                    have |= commands([g])
            hooks[event] = existing
    return out


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    template = json.loads(Path(sys.argv[1]).read_text())
    target = Path(sys.argv[2])
    try:
        project = json.loads(target.read_text()) if target.exists() else {}
    except json.JSONDecodeError as e:
        print(f"{target} is not valid JSON ({e}); left it alone. Fix it and sync again.", file=sys.stderr)
        return 1
    if not isinstance(project, dict):
        print(f"{target} is not a JSON object; left it alone.", file=sys.stderr)
        return 1
    merged = merge(template, project)
    if merged != project:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(merged, indent=2) + "\n")
        print(f"merged  {target}")
    else:
        print(f"ok      {target} (already has the template's hooks and rules)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
