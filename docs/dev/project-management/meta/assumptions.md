## 1: Close the stray-line and closer-line gaps in lib/frontmatter.py

- Tess: the point-8 cases use key `name` instead of `first`, because that test already puts "first: x" before the `earlier` lines.
- Tess: "- more" and "- a: b" in `STRAY_LINES` cover the "- item" case.
- Ivan: no code outside `lib/frontmatter.py` uses `_DOCUMENT_END` (confirmed afterwards with `rg` over lib and skills).
- Ivan: the CHANGELOG bullet goes at the end of the `### Fixed` list.

## 2: Warn on a skill link that cannot be checked in validate_skill.py

- Tess: the validator reaches the link target through `os.stat` or `Path.stat`, so the EIO and EPERM cases patch both.
- Tess: unchecked-link warnings appear in document order, and EPERM does not mean "missing".
- Tess: the locked-directory tests skip when the user can read a mode-000 directory.
- Ivan: the CHANGELOG bullet goes at the end of the `### Fixed` list.
