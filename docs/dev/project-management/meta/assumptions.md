## 1: Add iter_mcp_sources enumerator for every MCP definition source

- A present, non-null, non-object `mcpServers` includes falsy values (`[]`, `""`, `0`, `False`).
- A top-level `null` or an empty source file counts as unparseable (HIGH finding); a directory at a source path does too.
- A plugins manifest with no `plugins` key is silent.
- The plugin label comes from the cache path (`<name>@<marketplace>`).
- "Each path is reported once" means an equal finding is not appended to `problems` twice.
- A valid file shared by two sources (config == project/.claude) is yielded under both labels.

## 6: [D1] checks_security.py

- `"command": null` is malformed; null `args` and `env` are accepted.
- A plugin key whose value is not a list or object is not reported (read_installed_plugins drops it).

## 7: [D1] unloadable settings and non-object mcpServers

- A 4300-digit integer still loads; a string or number `mcpServers` counts as not an object.

## 9: [D1] shared test fixtures

- `home` stays opt-in per module, not autouse in conftest.

## 8: [D1] prose

- Projects with no `mcpServers` are left out of the jq output.
