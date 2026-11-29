package frames

import (
	"errors"
	"testing"
)

func isSpecError(err error) bool {
	for _, e := range []error{ErrHeader, ErrLength, ErrChecksum, ErrText, ErrIntList, ErrKind} {
		if errors.Is(err, e) {
			return true
		}
	}
	return false
}

func FuzzParse(f *testing.F) {
	f.Add([]byte("FR\x01\x00\x02hi\xd8\x93\x2a\xac")) // SPEC.md, example 1: "hi" with crc32("hi")
	f.Fuzz(func(t *testing.T, data []byte) {
		_, _, _, err := Parse(data)
		if err != nil && !isSpecError(err) {
			t.Fatalf("error outside SPEC.md: %v", err)
		}
	})
}
