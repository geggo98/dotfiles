#!/bin/sh
# Training run for the AOT cache (JDK 25, one-step workflow).
# Runs in the build stage of the dev image, after the fat JAR was extracted to app/.
set -eu
java -XX:AOTCacheOutput=app.aot \
  -Dspring.context.exit=onRefresh \
  -jar app/example-api.jar
