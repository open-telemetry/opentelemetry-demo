# Accounting Service

This service consumes new orders from a Kafka topic.

## Local Build

The project reads the generated protobuf definitions directly from the
repository-wide `pb/` directory, so no proto generation step is needed.

Navigate to `src/accounting` and execute:

```sh
dotnet build
```

## Tests

```sh
dotnet test --project tests/Accounting.Tests.csproj
```

## Kafka security configuration

The following environment variables configure the connection to Kafka:

- `KAFKA_SECURITY_PROTOCOL`: `PLAINTEXT` (default when unset), `SSL`,
  `SASL_PLAINTEXT` or `SASL_SSL`.
- `KAFKA_SASL_MECHANISM`: `PLAIN` (default), `SCRAM-SHA-256` or
  `SCRAM-SHA-512`. Only valid with `SASL_PLAINTEXT` or `SASL_SSL`.
- `KAFKA_SASL_USERNAME` / `KAFKA_SASL_PASSWORD`: credentials, required when a
  SASL security protocol is selected.
- `KAFKA_SSL_CA_LOCATION`: optional path to a CA bundle for `SSL` and
  `SASL_SSL` connections (for example, a private CA). When unset, the system
  trust store is used.

SASL settings without a SASL security protocol fail fast at startup instead of
being silently ignored.

## Docker Build

From the root directory, run:

```sh
docker compose build accounting
```

## Bump dependencies

To bump all dependencies run in Package manager:

```sh
Update-Package -ProjectName Accounting
```
