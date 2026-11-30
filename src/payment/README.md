# Payment Service

This service is responsible for processing and validating payments through the
application.

The payment API uses gRPC. In Docker Compose, the service exports traces,
metrics, and logs to the OpenTelemetry Collector using OTLP/HTTP with protobuf.

## Local Build

Copy the `demo.proto` file to this directory and run `npm ci`

## Docker Build

From the root directory, run:

```sh
docker compose build payment
```
