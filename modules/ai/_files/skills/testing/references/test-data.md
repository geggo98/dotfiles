# Test Data

Read this when you choose, capture, anonymise or construct data for a test. The one-line rules are in the `testing` skill, section "Test Data"; this file holds their detail.

## Realistic Data

Prefer data derived from the requirements or captured from a production system. Anonymise captured data before it goes anywhere near the repository:

- Pseudonymised data is still personal data. Replacing a name with a stable token is not anonymisation.
- Keep replacements consistent, so that foreign keys and joins still match.
- Rare combinations of values can identify a person. Generalise or remove them.
- Committing real data: the rule is in the `testing` skill, section "Test Data" ([SKILL.md](../SKILL.md#test-data)).

Document how each capture was made: command, source, date, system version and the anonymisation script. A newer version of the system will need a new capture, and someone must repeat the process. Use the template in [test-data-provenance.md](test-data-provenance.md). In examples, use placeholders such as `example-service` or `customer-0001`, never real system, project or person names.

## Corrupt Data

Test every interface with data the current system considers illegal, especially caches and databases. Migrations and manual edits create such data. Examples:

- old serialisation formats in a cache during a rolling deploy
- NULL values from before a constraint existed
- orphaned references and duplicates
- wrong character encoding and truncated values

Define the expected behaviour first: fail loudly, or skip the record. Either way, the message names the record, and one broken record does not stop the whole batch.

## Boundaries and Equivalence Classes

Test 0, 1, maximum, maximum + 1 and empty. For dates, test daylight saving changes, 29 February and the end of a month. For text, test Unicode normalisation (NFC and NFD), emoji and umlauts.

## Origin, Rationale and Limits

Origin of all rules in this file except the commit rule: part of the `testing` skill since its first version of 2026-11-14; no incident or user request is recorded for them, so the specific origin is unknown. The commit rule comes from the global agent rule `third-party-data.md`.

- **Realistic data.** Rationale: data the author invents shares the author's assumptions, so it misses the cases the author did not think of; requirements and captures bring them in. Limit: where neither exists, construct data and say so.
- **Anonymisation.** Rationale: Recital 26 of the GDPR (Regulation (EU) 2016/679) says that "Personal data which have undergone pseudonymisation, which could be attributed to a natural person by the use of additional information should be considered to be information on an identifiable natural person" (text read on gdpr-info.eu, 2026-11-28). Limit: data that never described a person, such as sensor readings of a machine, needs no anonymisation, but may still be internal infrastructure (`third-party-data.md`).
- **Provenance.** Rationale: without the command, source, date and version, nobody can repeat the capture when the system changes. Limit: data constructed in the test itself documents itself.
- **Corrupt data.** Rationale: validation runs on writes made after it existed; rows written before a constraint, by a migration or by hand bypass it, and the reading code meets them in production. Limit: an interface that reads only data its own process validated in the same run, with nothing persisted in between, cannot meet such data.
- **Boundaries and equivalence classes.** Rationale: off-by-one errors and calendar and encoding special cases sit at the edges of a class, not in its middle. Limit: none known.
