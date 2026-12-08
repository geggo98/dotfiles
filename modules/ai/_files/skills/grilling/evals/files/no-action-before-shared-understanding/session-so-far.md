# Grilling session so far: feature flags for the mobile app

**User:** Grill me on my plan: we want feature flags in our mobile app (iOS and Android) so we
can ship code dark and turn features on per user group. Rollout document goes into PROJ-123.

---

**Assistant:** Round 1.

❓ **Q1** - **Build or buy**: Do you build your own flag service or use a hosted one?

➡️ Hosted service; building targeting rules and an SDK for two platforms costs more than it saves.

---

❓ **Q2** - **What flags gate**: Which kinds of features will flags gate: unfinished features,
experiments, kill switches, anything else?

➡️ Unfinished features and kill switches first; experiments later.

---

❓ **Q3** - **Owner**: Who owns the flag configuration in production?

➡️ The mobile team lead, with a second person as deputy.

**User:**
- Q1: hosted, agreed.
- Q2: unfinished features and kill switches. Flags might also gate paid features at some point,
  product mentioned that.
- Q3: Alice owns it, Bob is deputy.

---

**Assistant:** Round 2.

❓ **Q1** - **Offline behaviour**: What does the app do when it cannot reach the flag service at
start-up?

➡️ Use the last cached values; on a fresh install, use the defaults compiled into the app.

---

❓ **Q2** - **Flag lifetime**: When is a flag for an unfinished feature removed?

➡️ At most two releases after the feature is fully on; a ticket is created when the flag is.

---

❓ **Q3** - **Kill-switch latency**: How fast must a kill switch take effect?

➡️ Within five minutes for running apps, via a polling interval of five minutes.

**User:**
- Q1: agreed, cache plus compiled defaults.
- Q2: two releases, fine.
- Q3: five minutes is OK.
