#!/bin/zsh
# Starts example-orders as a dev JVM: JBR, HotswapAgent, JDWP, nREPL on the classpath.
# Profiling added so we can watch latency while developing.
DEV_JAVA=/opt/dev/jbrsdk-25/bin/java
DEV_CP="$(./gradlew -q printReplClasspath)"

exec "$DEV_JAVA" \
  -XX:+AllowEnhancedClassRedefinition \
  -XX:HotswapAgent=external \
  -javaagent:/opt/dev/hotswap-agent-2.0.3.jar \
  --add-opens java.base/java.net=ALL-UNNAMED \
  --add-opens java.base/jdk.internal.loader=ALL-UNNAMED \
  -Dspring.devtools.restart.enabled=false \
  -agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=127.0.0.1:5005 \
  -XX:StartFlightRecording=name=perf,settings=profile \
  -cp "$DEV_CP" \
  com.example.orders.ReplMain \
  --spring.profiles.active=local-repl
