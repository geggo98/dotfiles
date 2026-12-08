#!/usr/bin/env python3
"""Fetch one record per id from the catalogue API and append it to results.jsonl.

usage: ./fetch_all.py ids.txt results.jsonl
"""
import json
import sys
import urllib.request

API = "https://api.example.com/v2/records/"


def fetch(record_id):
    with urllib.request.urlopen(API + record_id, timeout=30) as resp:  # about 2 s per call
        return json.load(resp)


def main():
    ids_path, out_path = sys.argv[1], sys.argv[2]
    ids = [line.strip() for line in open(ids_path) if line.strip()]
    failed = 0
    with open(out_path, "a") as out:
        for i, record_id in enumerate(ids, 1):
            try:
                record = fetch(record_id)
            except Exception as exc:
                print(f"{record_id}: {exc}", file=sys.stderr)
                failed += 1
                continue
            out.write(json.dumps({"id": record_id, "record": record}) + "\n")
            print(f"{i}/{len(ids)} {record_id}")
    print(f"done, {failed} failed")


if __name__ == "__main__":
    main()
