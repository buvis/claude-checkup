## 1: Add iter_mcp_sources enumerator for every MCP definition source

- A present, non-null, non-object `mcpServers` includes falsy values (`[]`, `""`, `0`, `False`).
- A top-level `null` or an empty source file counts as unparseable (HIGH finding); a directory at a source path does too.
- A plugins manifest with no `plugins` key is silent.
- The plugin label comes from the cache path (`<name>@<marketplace>`).
- "Each path is reported once" means an equal finding is not appended to `problems` twice.
- A valid file shared by two sources (config == project/.claude) is yielded under both labels.
