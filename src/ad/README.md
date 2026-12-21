# Ad Service

The Ad service provides advertisement based on context keys. If no context keys
are provided then it returns random ads.

## Feature Flags

The service reads the `adFailure`, `adHighCpu` and `adManualGc` flags from flagd
through OpenFeature. Set `FLAGD_PROTOCOL` to choose how it talks to flagd. It
must be `grpc` or `ofrep`, and any other value stops the service at startup.

| Variable | Default | Description |
| --- | --- | --- |
| `FLAGD_HOST` | `localhost` in code, `flagd` in Compose | Hostname of the flagd service. |
| `FLAGD_PORT` | `8013` | Port for the flagd gRPC API. Used when `FLAGD_PROTOCOL` is `grpc`. |
| `FLAGD_PROTOCOL` | `grpc` | Feature flag provider protocol. Supported values: `grpc` and `ofrep`. |
| `FLAGD_OFREP_PORT` | `8016` | Port for the flagd OFREP API. Used when `FLAGD_PROTOCOL` is `ofrep` and `OFREP_ENDPOINT` is not set. |
| `OFREP_ENDPOINT` | unset | Full OFREP base URL, for example `https://flagd.example.com`. Takes precedence over `FLAGD_HOST` and `FLAGD_OFREP_PORT` when `FLAGD_PROTOCOL` is `ofrep`. |

With `ofrep`, requests to flagd use a one-second timeout. If flagd cannot be
reached, flags evaluate to their defaults, so every flag stays off.

With `ofrep`, each `GetAds` call sends one request to flagd per flag, so a trace
shows three HTTP `POST` spans. With `grpc`, the provider caches these flag values
and flagd invalidates the cache when a flag changes.

If flagd stops responding, a request can take about three seconds longer, one
timeout per flag.

## Building Locally

The Ad service requires at least JDK 21 to build and uses gradlew to
compile/install/distribute. Gradle wrapper is already part of the source code.
To build Ad Service, run:

```sh
./gradlew installDist
```

It will create an executable script
`src/ad/build/install/oteldemo/bin/Ad`.

To run the Ad Service:

```sh
export AD_PORT=8080
export FEATURE_FLAG_GRPC_SERVICE_ADDR=featureflagservice:50053
./build/install/opentelemetry-demo-ad/bin/Ad
```

### Upgrading Gradle

If you need to upgrade the version of gradle then run

```sh
./gradlew wrapper --gradle-version <new-version>
```

## Building Docker

From the root of `opentelemetry-demo`, run:

```sh
docker build --file ./src/ad/Dockerfile ./
```

## OpenTelemetry configuration

The Java agent is configured with a
[declarative configuration file](https://opentelemetry.io/docs/zero-code/java/agent/declarative-configuration/),
the shared [`otel-config.yml`](../../otel-config.yml) at the root of the
repository, instead of `OTEL_*` environment variables. Docker Compose mounts it
into the container and points the agent at it through `OTEL_CONFIG_FILE`.

The file references environment variables such as
`OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_SERVICE_NAME` and
`OTEL_RESOURCE_ATTRIBUTES`, so those still need to be set. Its
`instrumentation/development.java` section configures the agent to capture
`demo.ad.request_type` and `demo.ad.response_type` from the ad response log's
Log4j context, and enables the SDK self-observability metrics.

When running outside the container with the Java agent, set
`OTEL_CONFIG_FILE` to the path of `otel-config.yml` to get the same telemetry.

## Custom metrics: bridging Prometheus to OpenTelemetry

The Ad service intentionally emits custom metrics in **two different ways**:

1. **OpenTelemetry SDK** (recommended): `adRequestsCounter`
   (`demo.ad.requests`) is created via `GlobalOpenTelemetry.getMeter(...)`
   and exported to the OTel Collector over OTLP.
2. **Prometheus client library**: `adsServedCounter`
   (`demo_ad_served_total{category}`) is created with the
   `io.prometheus:prometheus-metrics-core` library and exposed on a separate
   HTTP endpoint (`AD_PROMETHEUS_PORT`, default `9465`). The OTel Collector's
   `prometheus/ad` receiver scrapes this endpoint and forwards the metric
   into the same metrics pipeline.

The Prometheus-client path is included to demonstrate a **common pattern
during OpenTelemetry adoption**: organizations frequently already own a
significant amount of Prometheus instrumentation (in libraries, third-party
exporters, or legacy services) and want to ingest those metrics into an
OpenTelemetry-native pipeline without rewriting everything up front. The
Collector's `prometheus` receiver is the bridge that makes this possible.

**Recommendation**: this is a *transitional* pattern. Prefer the
OpenTelemetry SDK for new custom metrics, and migrate existing
Prometheus-client metrics to it - incremental migration as you touch
the surrounding code has proven successful in practice, but a focused
refactor works too; what matters is that the migration happens.
