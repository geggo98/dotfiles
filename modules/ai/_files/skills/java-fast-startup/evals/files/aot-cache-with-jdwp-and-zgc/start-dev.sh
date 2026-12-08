#!/bin/sh
# Start command of example-api in the dev environment (JDK 25).
# Developers attach their IDE debugger on port 5005.
set -eu
exec java \
  -XX:+UseZGC \
  -Xmx1g \
  -agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=*:5005 \
  -jar app/example-api.jar
