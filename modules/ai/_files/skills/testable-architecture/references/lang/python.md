# Python

Read this for Python idioms and tools behind the general rules. Versions checked on PyPI on 2026-11-27.

- **Ports:** `typing.Protocol` classes, passed as parameters with a production default (`../legacy-seams.md`, step 2). The run example in `../contract-tests.md` shows a port, a SQLite adapter, a fake and the contract suite.
- **Monkeypatching is a link seam.** `monkeypatch.setattr` replaces the attribute on the object the test names; a module that did `from x import y` before keeps its own reference to the original. The change is visible to every thread of the process. Use it for legacy code only.
- **File system:** pyfakefs 6.3.2, pytest fixture `fs`. Its limit: "pyfakefs will not work with Python libraries that use C libraries to access the file system" (https://github.com/pytest-dev/pyfakefs). Use `tmp_path` on the real file system for adapter tests.
- **Time:** time-machine 3.6.0 overwrites the C function pointer behind the clock functions, so its cost is constant; freezegun 1.5.5 scans every loaded module, so its cost grows with the module count and it misses references held in class attributes, default arguments and closures (Adam Johnson, author of time-machine, https://adamj.eu/tech/2026/08/03/python-time-machine-o1-freezegun-on/, 2026-08-03). time-machine's own docs state its limit: "other libraries using date/time system calls won't be mocked" (https://time-machine.readthedocs.io/en/latest/comparison.html). Both patch globally; an injected clock needs neither.
- **HTTP:** respx 0.23.1 for HTTPX: "To simulate a request error, pass a httpx.HTTPError subclass, or any Exception as side effect", for example `side_effect=httpx.ConnectTimeout` (https://lundberg.github.io/respx/guide/). responses 0.26.3 for requests: "You can pass an `Exception` as the body to trigger an error on the request" (https://github.com/getsentry/responses). Recordings with vcrpy 9.4.2: failure modes in `../test-doubles.md`.
- **Model-based checks:** Hypothesis 6.170.22 stateful testing runs operations "against both the real database and the in-memory representation of it" (https://hypothesis.readthedocs.io/en/latest/stateful.html); the fake is the model.
- **Real systems:** testcontainers 4.15.0.
- **Hash seed:** `PYTHONHASHSEED` fixes `str` and `bytes` hashing, and with it the order of sets of strings, across processes (`../infra/randomness.md`).
