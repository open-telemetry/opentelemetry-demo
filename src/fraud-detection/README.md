# Fraud Detection Service

This service receives new orders by a Kafka topic and returns cases which are
suspected of fraud.

## Business metrics

The existing order consumer records `demo.business.orders` (unit `{order}`) and
`demo.business.sales` (unit `{currency}`) through the OpenTelemetry API. The Java
agent supplies the SDK and exports the metrics. Sales multiply product prices by
quantities, exclude shipping, and use a `currency` attribute to keep currencies
separate.

Use `increase()` over a one-hour window for hourly order and sales totals,
grouping sales by currency. Counters reset on restart, and replayed Kafka
messages can count an order again. The metrics follow the existing consumer, so
`kafkaConsumerDead` pauses them and `kafkaQueueProblems` delays them.

## Feature Flags

The service reads the `kafkaConsumerDead` and `kafkaQueueProblems` flags from
flagd through OpenFeature. Set `FLAGD_PROTOCOL` to choose how it talks to flagd.
It must be `grpc` or `ofrep`, and any other value stops the service at startup.

| Variable | Default | Description |
| --- | --- | --- |
| `FLAGD_HOST` | `localhost` in code, `flagd` in Compose | Hostname of the flagd service. |
| `FLAGD_PORT` | `8013` | Port for the flagd gRPC API. Used when `FLAGD_PROTOCOL` is `grpc`. |
| `FLAGD_PROTOCOL` | `grpc` | Feature flag provider protocol. Supported values: `grpc` and `ofrep`. |
| `FLAGD_OFREP_PORT` | `8016` | Port for the flagd OFREP API. Used when `FLAGD_PROTOCOL` is `ofrep` and `OFREP_ENDPOINT` is not set. |
| `OFREP_ENDPOINT` | unset | Full OFREP base URL, for example `https://flagd.example.com`. Takes precedence over `FLAGD_HOST` and `FLAGD_OFREP_PORT` when `FLAGD_PROTOCOL` is `ofrep`. |

With `ofrep`, requests to flagd use a one-second timeout. If flagd cannot be
reached, flags evaluate to their defaults, so every flag stays off.

## Local Build

To build the protos and the service binary, run from the repo root:

```sh
cp -r ../../pb/ src/main/proto/
./gradlew shadowJar
```

## Docker Build

To build using Docker run from the repo root:

```sh
docker build -f ./src/fraud-detection/Dockerfile .
```

The container configures the Java agent to capture `messaging.destination.name`
and `messaging.consumer.group.name` from the consumer's Log4j context. When
running outside the container with the Java agent, configure
`OTEL_INSTRUMENTATION_LOG4J_APPENDER_EXPERIMENTAL_MDC_ATTRIBUTES_INCLUDED`
with those keys to export the same attributes.
