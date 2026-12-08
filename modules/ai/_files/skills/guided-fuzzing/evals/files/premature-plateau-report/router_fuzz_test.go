package router

import "testing"

func FuzzMatch(f *testing.F) {
	f.Add([]byte("\x01\x00\x05/a/:x/a/b"))
	f.Fuzz(func(t *testing.T, data []byte) {
		_, _ = MatchTable(data)
	})
}
