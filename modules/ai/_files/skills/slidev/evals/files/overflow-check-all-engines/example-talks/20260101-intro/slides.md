---
theme: default
title: Intro to Example Queue
---

# Intro to Example Queue

Alice, internal tech talk

---

# Part 2

- Point A of part 2
- Point B of part 2

---

# Part 3

- Point A of part 3
- Point B of part 3

---

# Part 4

- Point A of part 4
- Point B of part 4

---

# Part 5

- Point A of part 5
- Point B of part 5

---

# Part 6

- Point A of part 6
- Point B of part 6

---

# Part 7

- Point A of part 7
- Point B of part 7

---

# Part 8

- Point A of part 8
- Point B of part 8

---

# Part 9

- Point A of part 9
- Point B of part 9

---

# Part 10

- Point A of part 10
- Point B of part 10

---

# Part 11

- Point A of part 11
- Point B of part 11

---

# Part 12

- Point A of part 12
- Point B of part 12

---

# Part 13

- Point A of part 13
- Point B of part 13

---

# Part 14

- Point A of part 14
- Point B of part 14

---

# Part 15

- Point A of part 15
- Point B of part 15

---

# Part 16

- Point A of part 16
- Point B of part 16

---

# Part 17

- Point A of part 17
- Point B of part 17

---

# Part 18

- Point A of part 18
- Point B of part 18

---

# Part 19

- Point A of part 19
- Point B of part 19

---

# Metrics 20

| Metric | Value |
|---|---|
| jobs per second | 200 |
| retries | 20 |
| p95 latency ms | 205 |

---

# Metrics 21

| Metric | Value |
|---|---|
| jobs per second | 210 |
| retries | 21 |
| p95 latency ms | 215 |

---

# Metrics 22

| Metric | Value |
|---|---|
| jobs per second | 220 |
| retries | 22 |
| p95 latency ms | 225 |

---

# Metrics 23

| Metric | Value |
|---|---|
| jobs per second | 230 |
| retries | 23 |
| p95 latency ms | 235 |

---

# Metrics 24

| Metric | Value |
|---|---|
| jobs per second | 240 |
| retries | 24 |
| p95 latency ms | 245 |

---

# Metrics 25

| Metric | Value |
|---|---|
| jobs per second | 250 |
| retries | 25 |
| p95 latency ms | 255 |

---

# Metrics 26

| Metric | Value |
|---|---|
| jobs per second | 260 |
| retries | 26 |
| p95 latency ms | 265 |

---

# Queue settings, all of them

| Setting | Default | Meaning |
|---|---|---|
| option_1 | 1 | Controls behaviour number 1 of the queue worker |
| option_2 | 2 | Controls behaviour number 2 of the queue worker |
| option_3 | 3 | Controls behaviour number 3 of the queue worker |
| option_4 | 4 | Controls behaviour number 4 of the queue worker |
| option_5 | 5 | Controls behaviour number 5 of the queue worker |
| option_6 | 6 | Controls behaviour number 6 of the queue worker |
| option_7 | 7 | Controls behaviour number 7 of the queue worker |
| option_8 | 8 | Controls behaviour number 8 of the queue worker |
| option_9 | 9 | Controls behaviour number 9 of the queue worker |
| option_10 | 10 | Controls behaviour number 10 of the queue worker |
| option_11 | 11 | Controls behaviour number 11 of the queue worker |
| option_12 | 12 | Controls behaviour number 12 of the queue worker |
| option_13 | 13 | Controls behaviour number 13 of the queue worker |
| option_14 | 14 | Controls behaviour number 14 of the queue worker |
| option_15 | 15 | Controls behaviour number 15 of the queue worker |
| option_16 | 16 | Controls behaviour number 16 of the queue worker |
| option_17 | 17 | Controls behaviour number 17 of the queue worker |
| option_18 | 18 | Controls behaviour number 18 of the queue worker |
| option_19 | 19 | Controls behaviour number 19 of the queue worker |
| option_20 | 20 | Controls behaviour number 20 of the queue worker |
| option_21 | 21 | Controls behaviour number 21 of the queue worker |
| option_22 | 22 | Controls behaviour number 22 of the queue worker |

---

# Metrics 28

| Metric | Value |
|---|---|
| jobs per second | 280 |
| retries | 28 |
| p95 latency ms | 285 |

---

# Metrics 29

| Metric | Value |
|---|---|
| jobs per second | 290 |
| retries | 29 |
| p95 latency ms | 295 |

---

# Metrics 30

| Metric | Value |
|---|---|
| jobs per second | 300 |
| retries | 30 |
| p95 latency ms | 305 |

---

# Worker loop

```ts {monaco}
const step1 = await queue.pull({ timeoutMs: 100 }) // step 1
const step2 = await queue.pull({ timeoutMs: 200 }) // step 2
const step3 = await queue.pull({ timeoutMs: 300 }) // step 3
const step4 = await queue.pull({ timeoutMs: 400 }) // step 4
const step5 = await queue.pull({ timeoutMs: 500 }) // step 5
const step6 = await queue.pull({ timeoutMs: 600 }) // step 6
const step7 = await queue.pull({ timeoutMs: 700 }) // step 7
const step8 = await queue.pull({ timeoutMs: 800 }) // step 8
const step9 = await queue.pull({ timeoutMs: 900 }) // step 9
const step10 = await queue.pull({ timeoutMs: 1000 }) // step 10
const step11 = await queue.pull({ timeoutMs: 1100 }) // step 11
const step12 = await queue.pull({ timeoutMs: 1200 }) // step 12
const step13 = await queue.pull({ timeoutMs: 1300 }) // step 13
const step14 = await queue.pull({ timeoutMs: 1400 }) // step 14
const step15 = await queue.pull({ timeoutMs: 1500 }) // step 15
const step16 = await queue.pull({ timeoutMs: 1600 }) // step 16
const step17 = await queue.pull({ timeoutMs: 1700 }) // step 17
const step18 = await queue.pull({ timeoutMs: 1800 }) // step 18
const step19 = await queue.pull({ timeoutMs: 1900 }) // step 19
const step20 = await queue.pull({ timeoutMs: 2000 }) // step 20
const step21 = await queue.pull({ timeoutMs: 2100 }) // step 21
const step22 = await queue.pull({ timeoutMs: 2200 }) // step 22
const step23 = await queue.pull({ timeoutMs: 2300 }) // step 23
const step24 = await queue.pull({ timeoutMs: 2400 }) // step 24
const step25 = await queue.pull({ timeoutMs: 2500 }) // step 25
const step26 = await queue.pull({ timeoutMs: 2600 }) // step 26
const step27 = await queue.pull({ timeoutMs: 2700 }) // step 27
const step28 = await queue.pull({ timeoutMs: 2800 }) // step 28
const step29 = await queue.pull({ timeoutMs: 2900 }) // step 29
const step30 = await queue.pull({ timeoutMs: 3000 }) // step 30
const step31 = await queue.pull({ timeoutMs: 3100 }) // step 31
const step32 = await queue.pull({ timeoutMs: 3200 }) // step 32
const step33 = await queue.pull({ timeoutMs: 3300 }) // step 33
const step34 = await queue.pull({ timeoutMs: 3400 }) // step 34
const step35 = await queue.pull({ timeoutMs: 3500 }) // step 35
const step36 = await queue.pull({ timeoutMs: 3600 }) // step 36
const step37 = await queue.pull({ timeoutMs: 3700 }) // step 37
const step38 = await queue.pull({ timeoutMs: 3800 }) // step 38
const step39 = await queue.pull({ timeoutMs: 3900 }) // step 39
const step40 = await queue.pull({ timeoutMs: 4000 }) // step 40
```

---

# Metrics 32

| Metric | Value |
|---|---|
| jobs per second | 320 |
| retries | 32 |
| p95 latency ms | 325 |

---

# Metrics 33

| Metric | Value |
|---|---|
| jobs per second | 330 |
| retries | 33 |
| p95 latency ms | 335 |

---

# Metrics 34

| Metric | Value |
|---|---|
| jobs per second | 340 |
| retries | 34 |
| p95 latency ms | 345 |
