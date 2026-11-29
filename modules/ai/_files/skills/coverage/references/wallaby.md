# Wallaby

Read this when a JavaScript or TypeScript project may have Wallaby available and you want live coverage per test or the runtime value of an expression without editing code.

Wallaby (<https://wallabyjs.com>, vendor Wallaby Pty Ltd) runs a project's existing tests continuously and keeps results, branch-level coverage, execution traces and runtime values current. **Many of its features are commercial.** Use Wallaby only when a licence or access already exists on this machine. Otherwise use the default path: `+supercov` and the test runner's own coverage (`lang/javascript-typescript.md`). Facts below come from <https://wallabyjs.com/docs/features/ai>, <https://wallabyjs.com/ai>, <https://wallabyjs.com/oss> and <https://wallabyjs.com/download>, opened 2026-11-27, unless marked otherwise.

## What It Gives an Agent

Test runners: Jest, Vitest, node:test, Mocha, Jasmine, AVA, QUnit, Karma. Wallaby for Python is in beta (pytest, unittest).

| Capability | Use in this skill set |
|---|---|
| Failing tests and all tests, per project, file, or file and line | which tests reach a line |
| Covered lines for a file or for one test | live per-test coverage between full runs |
| Execution trace of one test across files | why a branch was or was not taken |
| Runtime values: evaluate an expression at a location, for all tests or one test, without editing code | the closest thing to a REPL for an agent; inputs for `coverage-closure` |
| `wallaby improve` workflow: "Without a target or criterion, it reviews source files with coverage at or below 95%" (<https://wallabyjs.com/docs/features/ai/>, section "Skills", read 2026-11-27) | a candidate list for `coverage-closure`, not a target |
| Snapshot updates per test, file or project | do not use to close a gap: a snapshot records current behaviour, it is no oracle |

Wallaby's coverage is a working aid. A coverage figure you report or gate on still comes from `+supercov` or the runner's coverage tool, named with its criterion (SKILL.md, Honesty Rules). Not checked: whether Wallaby reports `&&` operands or MC/DC.

## Two Routes

1. **Skills, recommended by the vendor for CLI agents.** The vendor publishes two skills in the repository `wallabyjs/skills` on GitHub: `wallaby-cli` (the agent's interface; it connects to a running editor instance or starts a background instance) and `wallaby` (workflows on top of it). That repository has no licence file, so its text is not copied into this repository. The Nix option `my.ai.wallaby.enable` (off by default) loads both skills from a pinned flake input (in the nix-darwin repository at `modules/agent-content.nix`). Do not install them any other way.
2. **MCP server, for agents without skills.** It connects only to a Wallaby instance that already runs in an editor. Not wired here: every agent in this configuration supports skills, and a stdio MCP server would start in every session.

## Licence and Access

- Commercial perpetual licences (named and company); a free licence for open-source projects (public GitHub project with an open-source licence and no paid versions or services around it); demo and trial licences.
- A licensed editor extension includes CLI access for the skills on the same machine.
- Without an editor licence, the vendor offers free beta access to the CLI. It starts with `wallaby access`, which asks for an email address and sends an activation link. Containers and cloud agents need a `WALLABY_CLI_TOKEN`, which "may require separate paid access after the beta".

**Never** start an activation, run `wallaby access`, type an email address, create a token, or install anything to obtain access. These are the user's own actions. Rationale: an activation binds a licence to a person and a machine, and the email address is personal data.

## Network and Telemetry

- The vendor's sandbox advice: agents "need write access to `~/.wallaby` and must be able to connect to Wallaby's update and telemetry servers" (`*.wallabyjs.com`, `www.google-analytics.com`).
- Telemetry: "By default, Wallaby collects anonymized feature use telemetry. … You can opt out of this telemetry by setting the `telemetry` option to `false` in your Wallaby.js configuration file." Confirmed on the current page <https://wallabyjs.com/docs/support/troubleshooting>, 2026-11-27, with the same wording as the v1 page. The opt-out does not cover the update server.
- The docs say the tests run locally. Whether source code is ever sent is not stated: unverified.

## No Installs by the Agent

The vendor's `wallaby-cli` skill says it installs the npm package `@wallabyjs/cli` when needed (version 1.0.29, published 2026-10-28, per <https://registry.npmjs.org/@wallabyjs%2fcli>). That must not happen here. Rationale: an unpinned `npm install` or `npx` download takes the newest release and bypasses the repository's 14-day supply-chain cooldown. The CLI belongs in the project as a devDependency that the user installs under the project's npm settings (`min-release-age`).

## When to Use It

Use Wallaby only when all three hold:

1. A licence or access already exists: the user enabled `my.ai.wallaby.enable` or says so. Do not probe by starting an activation.
2. `wallaby` is already installed: `node_modules/.bin/wallaby` in the project, or on PATH. If not, tell the user what is missing; run no `npm install`, no `npx` download, no `wallaby access`.
3. Telemetry: if the Wallaby configuration in use lacks `telemetry: false`, say so once and ask whether to go on. The answer holds for the session.

Origin: rule set by the user on 2026-11-27 ("many features are commercial: use them only when a licence is available"). If any condition fails, fall back to `+supercov` and the runner's coverage, without asking.
