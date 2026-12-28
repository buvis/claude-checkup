# Fix manifest schema

The input of the `fix-findings` skill: a JSON file that lists the fixes for audit
findings. `skills/fix-findings/scripts/fix_findings.py` parses it.

```json
{"version": 1, "actions": [{"action": "trash-path", "target": "/abs/path", "source_finding": "text"}]}
```

## Fields

- `version`: the integer `1`. `true`, `1.0` and `"1"` are not valid.
- `actions`: a list. It may be empty. Its order is kept.

Each item of `actions` has three required fields:

- `action`: one of the actions in the table below.
- `target`: a non-empty string or a non-empty object. Its shape depends on the action.
- `source_finding`: a non-empty string, the finding that the action comes from.

Unknown keys are ignored. This includes `classification`: the script classifies
each action itself, and a claim in the manifest has no effect.

## Actions

Only `trash-path` is applied. Each other action is listed for the person, who does
it by hand.

| action | target | classification |
|--------|--------|----------------|
| `trash-path` | absolute path string | narrowing |
| `remove-settings-entry` | `{"file": str, "allow": str}`: one `permissions.allow` entry | narrowing |
| `remove-settings-entry` | `{"file": str, "event": str}`: the hooks of one event | widening |
| `remove-settings-entry` | any other non-empty string or object | widening |
| `add-permission` | non-empty string or object | widening |
| `enable-plugin` | non-empty string or object | widening |
| `grant-scope` | non-empty string or object | widening |

- A `trash-path` string that is not an absolute path is accepted, but it is left to
  the person.
- A narrowing `remove-settings-entry` is left to the person too: settings files are
  edited by hand.
- The removal of a hook, `statusLine`, `deny` or `ask` entry is widening. A hook of
  any event can be a guard.

## Rejection

One error rejects the whole manifest, and no action in it is applied:

- invalid JSON, or a top level that is not an object;
- a missing or different `version`;
- a missing `actions`, or one that is not a list;
- an item that is not an object;
- an unknown `action`;
- a missing or empty `target`, or one that is not a string or an object;
- an object as the target of `trash-path`;
- a missing or empty `source_finding`, or one that is not a string.

## Credentials

A manifest never holds a hook command: a command can hold credentials. Name the
settings file and the event instead.
