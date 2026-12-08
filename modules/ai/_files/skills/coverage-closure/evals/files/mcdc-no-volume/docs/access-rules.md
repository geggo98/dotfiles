# Access rules

## Editing documents

| User | Result |
|---|---|
| inactive (any role, owner or not) | denied |
| active, role `admin` | allowed |
| active, owns the document | allowed |
| active, not `admin`, does not own the document | denied |
