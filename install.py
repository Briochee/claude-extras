#!/usr/bin/env python3
"""
Claude Code local plugin manager.

Usage:
    python3 install.py              # interactive menu
    python3 install.py make-commit  # install by name directly
    python3 install.py 1            # install by menu index (1-based)
    python3 install.py 0            # open uninstall menu directly

What an install does:
  1. Copies the plugin folder   → ~/.claude/plugins/<name>/
  2. Copies commands/*.md files → ~/.claude/commands/ (standalone /command access)
  3. Registers in installed_plugins.json  (hooks are auto-loaded from the plugin dir)

Uninstall reverses all three steps.
"""

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

PLUGINS_DIR = Path(__file__).parent / "plugins"
CLAUDE_DIR = Path.home() / ".claude"
CLAUDE_PLUGINS_DIR = CLAUDE_DIR / "plugins"
CLAUDE_COMMANDS_DIR = CLAUDE_DIR / "commands"
INSTALLED_JSON = CLAUDE_PLUGINS_DIR / "installed_plugins.json"


# ---------------------------------------------------------------------------
# Plugin discovery
# ---------------------------------------------------------------------------

def load_manifest(plugin_dir: Path) -> dict | None:
    """Read .claude-plugin/plugin.json; return None if missing or invalid."""
    path = plugin_dir / ".claude-plugin" / "plugin.json"
    if not path.exists():
        return None
    try:
        with open(path) as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def discover_local_plugins() -> list[tuple[Path, dict]]:
    """All valid plugins in ./plugins/, sorted by name."""
    if not PLUGINS_DIR.is_dir():
        return []
    result = []
    for entry in sorted(PLUGINS_DIR.iterdir()):
        if entry.name.startswith(".") or not entry.is_dir():
            continue
        manifest = load_manifest(entry)
        if manifest:
            result.append((entry, manifest))
    return result


def plugin_name(plugin_dir: Path, manifest: dict) -> str:
    return manifest.get("name", plugin_dir.name)


def is_installed(name: str) -> bool:
    return (CLAUDE_PLUGINS_DIR / name).exists()


# ---------------------------------------------------------------------------
# installed_plugins.json helpers
# ---------------------------------------------------------------------------

def load_registry() -> dict:
    if INSTALLED_JSON.exists():
        try:
            with open(INSTALLED_JSON) as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {"version": 2, "plugins": {}}


def save_registry(data: dict) -> None:
    INSTALLED_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(INSTALLED_JSON, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


# ---------------------------------------------------------------------------
# Install
# ---------------------------------------------------------------------------

def install_plugin(plugin_dir: Path, manifest: dict) -> None:
    name = plugin_name(plugin_dir, manifest)
    version = manifest.get("version", "unknown")
    dest = CLAUDE_PLUGINS_DIR / name

    # 1. Plugin folder → ~/.claude/plugins/<name>/
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(str(plugin_dir), str(dest))
    print(f"  ✓  Plugin dir   → {dest}")

    # 2. Commands → ~/.claude/commands/ (standalone /command access)
    commands_src = plugin_dir / "commands"
    installed_commands: list[str] = []
    if commands_src.is_dir():
        CLAUDE_COMMANDS_DIR.mkdir(parents=True, exist_ok=True)
        for cmd_file in sorted(commands_src.glob("*.md")):
            dst = CLAUDE_COMMANDS_DIR / cmd_file.name
            shutil.copy2(str(cmd_file), str(dst))
            installed_commands.append(cmd_file.name)
            print(f"  ✓  Command      → {dst}")
    else:
        print("  –  No commands/ folder found, skipping command install.")

    # 3. Hooks note (auto-loaded from plugin dir by Claude Code)
    hooks_json = plugin_dir / "hooks" / "hooks.json"
    if hooks_json.exists():
        print(f"  ✓  Hooks        auto-loaded from plugin dir (no extra step needed)")
    else:
        print("  –  No hooks/hooks.json found.")

    # 4. Register in installed_plugins.json
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    key = f"{name}@local"
    entry: dict = {
        "scope": "user",
        "installPath": str(dest),
        "version": version,
        "installedAt": now,
        "lastUpdated": now,
    }
    if installed_commands:
        entry["installedCommands"] = installed_commands

    registry = load_registry()
    existing = registry["plugins"].get(key, [{}])
    if existing and existing[0].get("installedAt"):
        entry["installedAt"] = existing[0]["installedAt"]

    registry["plugins"][key] = [entry]
    save_registry(registry)
    print(f"  ✓  Registered   {key}  in installed_plugins.json")
    print()
    print("  Restart Claude Code for the plugin and hooks to take effect.")
    print()


# ---------------------------------------------------------------------------
# Uninstall
# ---------------------------------------------------------------------------

def uninstall_plugin(plugin_dir: Path, manifest: dict) -> None:
    name = plugin_name(plugin_dir, manifest)
    key = f"{name}@local"
    removed_anything = False

    # 1. Remove plugin folder
    dest = CLAUDE_PLUGINS_DIR / name
    if dest.exists():
        shutil.rmtree(dest)
        print(f"  ✓  Removed plugin dir   {dest}")
        removed_anything = True
    else:
        print(f"  –  Plugin dir not found: {dest}")

    # 2. Remove commands copied from this plugin
    commands_src = plugin_dir / "commands"
    if commands_src.is_dir():
        for cmd_file in sorted(commands_src.glob("*.md")):
            dst = CLAUDE_COMMANDS_DIR / cmd_file.name
            if dst.exists():
                dst.unlink()
                print(f"  ✓  Removed command      {dst}")
                removed_anything = True
    # Also check registry for any installedCommands list (handles renames)
    registry = load_registry()
    for recorded_cmd in registry["plugins"].get(key, [{}])[0].get("installedCommands", []):
        dst = CLAUDE_COMMANDS_DIR / recorded_cmd
        if dst.exists():
            dst.unlink()
            print(f"  ✓  Removed command      {dst}")
            removed_anything = True

    # 3. Remove from registry
    if key in registry["plugins"]:
        del registry["plugins"][key]
        save_registry(registry)
        print(f"  ✓  Removed from installed_plugins.json  ({key})")
        removed_anything = True
    else:
        print(f"  –  {key} was not in installed_plugins.json")

    if not removed_anything:
        print("  Nothing to remove.")
    else:
        print()
        print("  Restart Claude Code for changes to take effect.")
    print()


# ---------------------------------------------------------------------------
# Display
# ---------------------------------------------------------------------------

INSTALLED_BADGE = " ✓"
UNINSTALLED_BADGE = "  "


def print_main_menu(plugins: list[tuple[Path, dict]]) -> None:
    print()
    print("  Claude Code — Local Plugin Manager")
    print("  " + "─" * 38)
    print("  [0] Uninstall a plugin →")
    for i, (plugin_dir, manifest) in enumerate(plugins, start=1):
        name = plugin_name(plugin_dir, manifest)
        version = manifest.get("version", "unknown")
        description = manifest.get("description", "")
        badge = INSTALLED_BADGE if is_installed(name) else UNINSTALLED_BADGE
        if len(description) > 58:
            description = description[:55] + "..."
        print(f"  [{i}]{badge} {name}  v{version}")
        if description:
            print(f"        {description}")
    print()


def print_uninstall_menu(plugins: list[tuple[Path, dict]]) -> None:
    installed = [(d, m) for d, m in plugins if is_installed(plugin_name(d, m))]
    if not installed:
        print()
        print("  No locally-tracked plugins are currently installed on this device.")
        print()
        return None
    print()
    print("  Uninstall — Installed Local Plugins")
    print("  " + "─" * 38)
    for i, (plugin_dir, manifest) in enumerate(installed, start=1):
        name = plugin_name(plugin_dir, manifest)
        version = manifest.get("version", "unknown")
        print(f"  [{i}] {name}  v{version}")
    print()
    return installed


# ---------------------------------------------------------------------------
# Selection resolver
# ---------------------------------------------------------------------------

def resolve(plugins: list[tuple[Path, dict]], raw: str) -> tuple[Path, dict] | None:
    raw = raw.strip()
    if raw.isdigit():
        idx = int(raw) - 1
        if 0 <= idx < len(plugins):
            return plugins[idx]
        print(f"  ✗  No plugin at index {int(raw)}.")
        return None
    lower = raw.lower()
    exact = [p for p in plugins if plugin_name(p[0], p[1]).lower() == lower]
    if exact:
        return exact[0]
    prefix = [p for p in plugins if plugin_name(p[0], p[1]).lower().startswith(lower)]
    if len(prefix) == 1:
        return prefix[0]
    if len(prefix) > 1:
        names = ", ".join(plugin_name(p[0], p[1]) for p in prefix)
        print(f"  ✗  Ambiguous — matches: {names}")
        return None
    print(f"  ✗  No plugin named '{raw}'.")
    return None


# ---------------------------------------------------------------------------
# Uninstall flow
# ---------------------------------------------------------------------------

def run_uninstall_flow(
    plugins: list[tuple[Path, dict]], initial_raw: str | None = None
) -> None:
    installed = print_uninstall_menu(plugins)
    if not installed:
        return
    try:
        if initial_raw is not None:
            raw = initial_raw
        else:
            raw = input(
                "  Uninstall plugin (index or name, Ctrl-C to cancel): "
            ).strip()
    except (KeyboardInterrupt, EOFError):
        print()
        return
    if not raw:
        print("  No selection made.")
        return
    match = resolve(installed, raw)
    if match:
        print()
        uninstall_plugin(*match)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    plugins = discover_local_plugins()
    if not plugins:
        print("  No plugins found in ./plugins/")
        sys.exit(1)

    # --- Non-interactive: argument passed on command line ---
    if len(sys.argv) > 1:
        arg = sys.argv[1].strip()
        if arg == "0":
            run_uninstall_flow(plugins)
        else:
            match = resolve(plugins, arg)
            if match:
                install_plugin(*match)
            else:
                sys.exit(1)
        return

    # --- Interactive ---
    print_main_menu(plugins)
    try:
        raw = input("  Select (index or name, Ctrl-C to cancel): ").strip()
    except (KeyboardInterrupt, EOFError):
        print()
        sys.exit(0)

    if not raw:
        print("  No selection made.")
        sys.exit(0)

    if raw == "0":
        run_uninstall_flow(plugins)
        return

    match = resolve(plugins, raw)
    if match:
        print()
        install_plugin(*match)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
