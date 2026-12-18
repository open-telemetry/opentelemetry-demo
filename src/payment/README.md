# Payment Service

This service is responsible for processing and validating payments through the
application.

The payment API uses gRPC. In Docker Compose, the service exports traces,
metrics, and logs to the OpenTelemetry Collector using OTLP/HTTP with protobuf.

## Configuration

| Variable         | Default                                    | Description                                                                                           |
|------------------|--------------------------------------------|-------------------------------------------------------------------------------------------------------|
| `FLAGD_HOST`     | `localhost`                                | Hostname of the flagd service.                                                                        |
| `FLAGD_PORT`     | `8013`                                     | Port for the flagd gRPC API.                                                                          |
| `FLAGD_PROTOCOL` | `grpc`                                     | Feature flag provider protocol. Supported values: `grpc` and `ofrep`.                                 |
| `OFREP_ENDPOINT` | `http://${FLAGD_HOST}:${FLAGD_OFREP_PORT}` | Full OFREP base URL used when `FLAGD_PROTOCOL` is `ofrep` (for example `https://flagd.example.com/`). |

## Local Build

Copy the `demo.proto` file to this directory and run `npm ci`

## Docker Build

From the root directory, run:

```sh
docker compose build payment
```
