# Clojure

Read this when you fuzz Clojure code; it holds only what differs from the general rules and from `java.md`.

## Tools (checked 2026-11-27)

- **No maintained Clojure fuzz harness library** was found (searched 2026-11-27; unverified that none exists). Jazzer runs on the bytecode that Clojure generates and lists Clojure as a repository topic.
- **test.check** generates property-based inputs without coverage guidance; last commit 2025-12.
- **Coverage of a corpus**: cloverage measures forms and lines, **no branches** (`coverage`, `references/lang/clojure.md`). An uncovered `if` arm is visible only as an unexecuted form.

## Minimal Harness

Not fuzzed: no Clojure project was set up while this skill was written (2026-11-27). Run on 2026-11-28: AOT-compiled with Clojure 1.12.5 against a stub `example.frames` and called once with `(byte-array 3)`; not run under Jazzer. A class with a static `fuzzerTestOneInput(byte[])` for the standalone Jazzer driver, generated with `gen-class` and AOT-compiled:

```clojure
(ns example.frame-fuzzer
  (:require [example.frames])        ; without it, AOT compilation fails with ClassNotFoundException
  (:gen-class
   :methods [^:static [fuzzerTestOneInput [bytes] void]]))

(defn -fuzzerTestOneInput [^bytes data]
  (try
    (example.frames/parse-frame data)
    (catch clojure.lang.ExceptionInfo e
      (when-not (= :frame/rejected (:type (ex-data e)))
        (throw e)))))
```

## Pitfalls

- Clojure compiles much code into generic calls (`clojure.lang.RT`, keyword lookups). Comparison feedback sees fewer direct comparisons than in Java, so magic values need a dictionary more often. Origin: reasoning, not measured.
- Rejections often come as `ex-info`. Catch only those whose `ex-data` the contract documents; rethrow the rest, as above.
- Without branch coverage, find blockers by reading the code at the first unexecuted form.
