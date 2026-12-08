#!/bin/zsh
# Convert every .wav in in/ to .flac in out/ with audioconv.
# usage: ./convert_all.zsh in out

src=$1 dst=$2
ok=0 failed=0

fail() {
  print -u2 "FAILED: $f"
  (( failed++ ))
}

for f in $src/*.wav; do
  name=${f:t:r}
  audioconv "$f" "$dst/$name.flac" && (( ++ok )) || fail
done

print "$ok converted, $failed failed"
(( failed == 0 ))
