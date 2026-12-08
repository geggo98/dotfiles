---
theme: default
title: Intro to Example Queue
---

# Intro to Example Queue

Alice, internal tech talk

---

# What it does

- Accepts jobs over HTTP
- Retries failed jobs three times
- Reports metrics per queue

---

# A job in code

```ts
await queue.push({ kind: 'resize', file: 'photo.png' })
```

---

# Questions?
