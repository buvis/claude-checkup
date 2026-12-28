## 1: Correct the Unreleased changelog lines
- The new Python 3.9 line sits at the end of Changed.

## 2: Name jq and the network need in README
- "Below the python3 item" means right after its last wrapped line.

## 3: Describe the plugin without a number of audits
- In marketplace.json the plugin entry description changed, not the top-level one.

## 4: Remove private pointers from report texts
- The SKILL.md lines after the replaced sentence were rewrapped.

## 6: Correct the authoring skill text
- The two new sentences form their own paragraph; changed paragraphs rewrapped.

## 7: Send plugin skill findings to the source repo
- The new fix text also applies to CHANGELOG.md and denied-instruction findings of plugin skills.

## 8: Make the nesting test independent of the Python build
- audit_context calls json.loads through the json module.
