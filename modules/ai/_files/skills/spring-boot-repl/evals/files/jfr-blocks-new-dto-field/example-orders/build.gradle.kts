plugins {
    java
    id("org.springframework.boot") version "4.0.1"
    id("io.spring.dependency-management") version "1.1.7"
}

group = "com.example"
version = "0.1.0-SNAPSHOT"

java {
    toolchain { languageVersion = JavaLanguageVersion.of(25) }
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    // Spring Boot 4 brings Jackson 3 (tools.jackson.databind) by default.
    implementation("org.springframework.boot:spring-boot-starter-json")
    developmentOnly("nrepl:nrepl:1.3.1")
    developmentOnly("org.clojure:clojure:1.12.0")
}
