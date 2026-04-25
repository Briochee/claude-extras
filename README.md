# claude-extras
Repo for certifications earned by Rio Simpson, and a library of custom tools, skills, and plugins

## Certificates

Certificates earned by Rio Simpson through Anthropic Academy are tracked in this repo. For the full list and verification links, see [verify-certificates.md](verify-certificates.md).

## Installing Plugins

Plugins live in `plugins/`. Each plugin is a directory with a `.claude-plugin/plugin.json` manifest.

### Quick install

```bash
python3 install.py
```

This opens an interactive menu. Plugins already installed on the device are marked with a `✓`. Enter the index number or plugin name to install.

### Direct install

```bash
python3 install.py make-commit   # install by name
python3 install.py 1             # install by menu index (1-based)
```

### Uninstall

```bash
python3 install.py 0             # opens the uninstall menu
```

Only plugins currently installed on the device are listed. Enter the index or name to remove.

### What an install does

1. Copies the plugin folder to `~/.claude/plugins/<name>/`
2. Copies any `commands/*.md` files to `~/.claude/commands/` so commands are available as `/command-name` (not just `/<plugin>:<command>`)
3. Registers the plugin in `~/.claude/plugins/installed_plugins.json` under the key `<name>@local`
4. Hooks defined in the plugin's `hooks/hooks.json` are auto-loaded by Claude Code from the plugin directory — no extra step required

Uninstall reverses all four steps.

> **Note:** Restart Claude Code after installing or uninstalling a plugin for changes to take effect.
