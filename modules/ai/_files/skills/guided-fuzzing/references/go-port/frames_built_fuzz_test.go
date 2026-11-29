package frames

import (
	"encoding/binary"
	"errors"
	"hash/crc32"
	"testing"
	"unicode/utf8"
)

// FuzzBuilt removes the CRC blocker in the harness: the fuzzer picks kind and payload,
// the harness writes length and CRC as SPEC.md defines them. The parser is unchanged.
// Round trip, oracle: SPEC.md, "Frame format, version 1": kind 1 is UTF-8 text, kind 2 holds
// signed 32-bit integers, big-endian; the rejections and their order.
func FuzzBuilt(f *testing.F) {
	f.Add(byte(1), []byte("hi")) // SPEC.md, example 1
	f.Fuzz(func(t *testing.T, kind byte, payload []byte) {
		if len(payload) > 0xFFFF {
			return
		}
		data := []byte{'F', 'R', kind, 0, 0}
		binary.BigEndian.PutUint16(data[3:], uint16(len(payload)))
		data = append(data, payload...)
		data = binary.BigEndian.AppendUint32(data, crc32.ChecksumIEEE(payload))
		gotKind, text, ints, err := Parse(data)
		switch {
		case kind == 1 && utf8.Valid(payload):
			if err != nil || gotKind != "text" || text != string(payload) {
				t.Fatalf("text %q: got %q %q %v", payload, gotKind, text, err)
			}
		case kind == 2 && len(payload)%4 == 0:
			if err != nil || gotKind != "ints" || len(ints) != len(payload)/4 {
				t.Fatalf("ints % x: got %q %v %v", payload, gotKind, ints, err)
			}
			for i, v := range ints {
				if want := int32(binary.BigEndian.Uint32(payload[4*i:])); v != want {
					t.Fatalf("ints % x: value %d is %d, want %d", payload, i, v, want)
				}
			}
		case kind == 1 && !errors.Is(err, ErrText),
			kind == 2 && !errors.Is(err, ErrIntList),
			kind != 1 && kind != 2 && !errors.Is(err, ErrKind):
			t.Fatalf("kind %d, payload % x: got error %v", kind, payload, err)
		}
	})
}
