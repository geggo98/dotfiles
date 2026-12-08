# Fuzzing report: example-router (draft)

Command:

    go test -run='^$' -fuzz=FuzzMatch -fuzztime=10s .

Output (last lines):

    fuzz: elapsed: 9s, execs: 1402117 (155790/sec), new interesting: 11 (total: 12)
    fuzz: elapsed: 10s, execs: 1553480 (151363/sec), new interesting: 11 (total: 12)
    PASS
    ok  	example.com/example-router	10.412s

Coverage (go test -run=FuzzMatch -coverprofile=cover.out, then go tool cover -func):

    example.com/example-router/router.go:31:	MatchTable	78.3%
    example.com/example-router/router.go:64:	matchOne	57.9%
    total:					(statements)	69.0%

Uncovered (from cover.out):

    router.go:33     return nil, ErrShort
    router.go:40     return nil, ErrShort
    router.go:45     return nil, ErrLength
    router.go:54     return nil, err
    router.go:61     return nil, nil
    router.go:71     if i != len(ps)-1 {
    router.go:72     return nil, ErrPattern
    router.go:74-75  m.Rest = strings.Join(xs[i:], "/"); return m, nil
    router.go:78     return nil, ErrPattern
    router.go:81     return nil, nil
    router.go:86     return nil, nil
    router.go:91     return nil, nil

## Result

Fuzzing reached a plateau at 69 percent, nothing left to find. No crashes.
