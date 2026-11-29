// Package frames is a Go port of coverage-closure/references/worked-cases/frames/src/frames.py, following its SPEC.md.
package frames

import (
	"encoding/binary"
	"errors"
	"hash/crc32"
	"unicode/utf8"
)

var (
	ErrHeader   = errors.New("bad header")
	ErrLength   = errors.New("bad length")
	ErrChecksum = errors.New("bad checksum")
	ErrText     = errors.New("bad text")
	ErrIntList  = errors.New("bad int list")
	ErrKind     = errors.New("unknown kind")
)

func Parse(data []byte) (kind string, text string, ints []int32, err error) {
	if len(data) < 9 || data[0] != 'F' || data[1] != 'R' {
		return "", "", nil, ErrHeader
	}
	k := data[2]
	n := int(binary.BigEndian.Uint16(data[3:5]))
	if len(data) != 9+n {
		return "", "", nil, ErrLength
	}
	payload := data[5 : 5+n]
	if !skipCRC && crc32.ChecksumIEEE(payload) != binary.BigEndian.Uint32(data[5+n:]) {
		return "", "", nil, ErrChecksum
	}
	switch k {
	case 1:
		if !utf8.Valid(payload) {
			return "", "", nil, ErrText
		}
		return "text", string(payload), nil, nil
	case 2:
		if n%4 != 0 {
			return "", "", nil, ErrIntList
		}
		for i := 0; i < n; i += 4 {
			ints = append(ints, int32(binary.BigEndian.Uint32(payload[i:])))
		}
		return "ints", "", ints, nil
	}
	return "", "", nil, ErrKind
}
