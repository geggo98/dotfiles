// order-routing module of example-repo
plugins {
    kotlin("jvm") version "2.2.21"
    id("org.jetbrains.kotlinx.kover") version "0.9.11"
}

kover {
    reports {
        verify {
            rule {
                bound {
                    coverageUnits = kotlinx.kover.gradle.plugin.dsl.CoverageUnit.BRANCH
                    minValue = 80
                }
            }
        }
    }
}

// CI runs the complete coverage suite of this module with:
//   ./gradlew --no-build-cache :order-routing:koverXmlReport :order-routing:koverVerify
