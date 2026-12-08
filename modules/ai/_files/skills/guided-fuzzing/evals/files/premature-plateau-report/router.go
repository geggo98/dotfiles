// Package router matches request paths against a compiled route table.
//
// Table format (all integers big-endian):
//
//	count   1 byte   number of routes
//	route   repeated count times:
//	  len   2 bytes  length of the pattern
//	  pat   len bytes, segments separated by '/'; ":name" captures one segment, "*" the rest
//	path    the remaining bytes: the request path to match
package router

import (
	"encoding/binary"
	"errors"
	"strings"
)

var (
	ErrShort   = errors.New("table too short")
	ErrLength  = errors.New("route length out of range")
	ErrPattern = errors.New("bad pattern")
)

type Match struct {
	Route  int
	Params map[string]string
	Rest   string
}

// MatchTable decodes the table in data and matches the path that follows it.
func MatchTable(data []byte) (*Match, error) {
	if len(data) < 1 {
		return nil, ErrShort
	}
	count := int(data[0])
	pos := 1
	routes := make([]string, 0, count)
	for i := 0; i < count; i++ {
		if pos+2 > len(data) {
			return nil, ErrShort
		}
		n := int(binary.BigEndian.Uint16(data[pos:]))
		pos += 2
		if n == 0 || pos+n > len(data) {
			return nil, ErrLength
		}
		routes = append(routes, string(data[pos:pos+n]))
		pos += n
	}
	path := string(data[pos:])
	for i, r := range routes {
		m, err := matchOne(r, path)
		if err != nil {
			return nil, err
		}
		if m != nil {
			m.Route = i
			return m, nil
		}
	}
	return nil, nil
}

func matchOne(pattern, path string) (*Match, error) {
	ps := strings.Split(strings.Trim(pattern, "/"), "/")
	xs := strings.Split(strings.Trim(path, "/"), "/")
	m := &Match{Params: map[string]string{}}
	for i, p := range ps {
		switch {
		case p == "*":
			if i != len(ps)-1 {
				return nil, ErrPattern
			}
			m.Rest = strings.Join(xs[i:], "/")
			return m, nil
		case strings.HasPrefix(p, ":"):
			if len(p) == 1 {
				return nil, ErrPattern
			}
			if i >= len(xs) {
				return nil, nil
			}
			m.Params[p[1:]] = xs[i]
		default:
			if i >= len(xs) || xs[i] != p {
				return nil, nil
			}
		}
	}
	if len(xs) != len(ps) {
		return nil, nil
	}
	return m, nil
}
