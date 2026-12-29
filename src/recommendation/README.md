# Recommendation Service

This service provides recommendations for other products based on the currently
selected product.

> [!NOTE]
> This service uses the OpenTelemetry Spring Boot starter so the demo shows a
> second way to instrument Java. It is not the default recommendation. The
> default choice for Spring Boot applications is the OpenTelemetry Java agent,
> which the [ad service](../ad/README.md) uses. The
> [Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/)
> page explains when the starter is the better fit.

It is a Spring Boot 4 application. The gRPC API is served with Spring gRPC, and
the telemetry comes from the OpenTelemetry Spring Boot starter plus the
OpenTelemetry gRPC instrumentation library, so no Java agent is involved.

Catalog calls have a two-second deadline, so a catalog that stops responding
does not hold recommendation requests open indefinitely. Set
`RECOMMENDATION_CATALOG_TIMEOUT_MS` to change this timeout in milliseconds.

## Feature Flags

The service reads the `recommendationCacheFailure` flag from flagd through
OpenFeature. Set `FLAGD_PROTOCOL` to choose how it talks to flagd. It must be
`grpc` or `ofrep`, and any other value stops the service at startup.

| Variable | Default | Description |
| --- | --- | --- |
| `FLAGD_HOST` | `localhost` in code, `flagd` in Compose | Hostname of the flagd service. |
| `FLAGD_PORT` | `8013` | Port for the flagd gRPC API. Used when `FLAGD_PROTOCOL` is `grpc`. |
| `FLAGD_PROTOCOL` | `grpc` | Feature flag provider protocol. Supported values: `grpc` and `ofrep`. |
| `OFREP_ENDPOINT` | None in code, `http://${FLAGD_HOST}:${FLAGD_OFREP_PORT}` in Compose | Full OFREP base URL used when `FLAGD_PROTOCOL` is `ofrep` (for example `https://flagd.example.com/`). |

With `ofrep`, the service stops at startup if `OFREP_ENDPOINT` is not set.
Requests to flagd use a one-second timeout. If flagd cannot be reached, flags
evaluate to their defaults, so every flag stays off.

## Local Build

Requires JDK 21 or newer. The protobuf classes are generated from
`../../pb/demo.proto` as part of the Gradle build:

```sh
./gradlew build
```

## Docker Build

From the root directory, run:

```sh
docker compose build recommendation
```
