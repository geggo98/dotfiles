# Environment Discovery: Hosts, Keys and Record Files of a Repository

Read this before you assume hosts, keys or files in a repository, and before you propose any change to its sops files.
The skill stays general; what is specific to a repository stands in that repository's own documents.

## Rules

1. Look for a repository document that links to this skill or mentions `.sops.yaml`, and read it before you assume hosts, keys or files.
2. When you propose anything, name in your first reply the repository documents you read, for example that document and `.sops.yaml`.
3. The scripts find the rotation ledger and the plain-key and clearance records by their markers in tracked Markdown files: `<!-- sops-ledger:begin -->`, `<!-- sops-plain-keys:begin -->` and `<!-- sops-clearance:begin -->`.
4. If no such file exists, the audit treats every exposed key as open. Propose such a file to the user; do not create it.

Origin: review finding of 2026-12-06 on paths and ledger discovery; naming the documents read, from the eval run of that day.
The section moved here from SKILL.md on 2026-12-06, when SKILL.md was split into smaller parts.
Rationale: the skill stays general; host names and decisions belong to the repository. Naming the documents lets the user see that a proposal rests on them.
Limits: marker discovery uses `git grep`, so it finds only tracked files.
