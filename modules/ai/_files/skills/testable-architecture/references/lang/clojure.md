# Clojure

Read this for Clojure idioms behind the general rules, and for the `with-redefs` pitfalls. Versions checked on Clojars and GitHub on 2026-11-27.

- **Ports:** a protocol per infrastructure, implemented by a record for the real adapter and by a record (or `reify`) over an atom for the fake.
- **System map:** Component 1.2.0 (https://github.com/stuartsierra/component) or Integrant 1.0.1 (https://github.com/weavejester/integrant). Component: the dependency model "makes it easy to swap in "stub" or "mock" implementations of a component for testing purposes" with `assoc`, "without relying on time-dependent constructs, such as `with-redefs` or `binding`, which are often subject to race conditions in multi-threaded code". With Integrant, replace the component's entry in the configuration map before `ig/init`, and `ig/halt!` afterwards.
- **`with-redefs` changes the root binding.** Its docstring: "These temporary changes will be visible in all threads" (https://clojuredocs.org/clojure.core/with-redefs). Parallel tests see each other's redefinitions, and a background thread started by the code keeps the fake after the test ends.
- **Direct linking defeats it.** "var redefinitions will not be seen by code that has been compiled with direct linking"; `clojure.core` itself is compiled that way since Clojure 1.8, and a var marked `^:redef` or `^:dynamic` is exempt (https://clojure.org/reference/compilation). A redefined core function can therefore stay in effect for your code and not for core's own callers.
- **Lazy sequences escape it.** A lazy sequence realised after the `with-redefs` body ends calls the original function; force the values inside the body (secondary: https://modulolotus.net/blog/2022-06-22-tidd).
- Use `with-redefs` only as a temporary link seam in legacy code (`../legacy-seams.md`), not as the design.
- **Contract suite:** a function that takes a factory and makes the `is` assertions, for example `(defn store-contract [make-store] ...)`, and one `deftest` per implementation that calls it: `(deftest atom-store-contract (store-contract atom-store))`. Run on 2026-11-28 with Clojure 1.12.5 (`java -cp <clojure jars> clojure.main c.clj`): a fake that dropped the duplicate-key check failed 2 of the 3 assertions, the honest fake passed.
- **Clock:** take a `java.time.InstantSource` through interop, as in `java.md`; a test passes `(java.time.InstantSource/fixed ...)` or a reified fake over an atom.
- **Real systems:** Testcontainers lists Clojure among its languages (https://testcontainers.com/); Java libraries such as Jimfs work through interop (`java.md`).
- **Interleavings and simulation:** no Clojure-specific tool (`coverage-closure`, `references/seams-and-faults.md`).
