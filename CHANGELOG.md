# Changelog

Changelog entries are managed with individual fragment files under
[`.chloggen`](./.chloggen), one per pull request. The unreleased changes are
the set of fragment files currently in that directory. Do not edit released
sections by hand; add a fragment instead (see the
[contributing guide](./CONTRIBUTING.md#adding-a-changelog-entry)). At release
time, `make chlog-update VERSION=x.x.x` folds those fragments into a new
version section directly below the marker and deletes them.

<!-- next version -->

## 3.2.0

### Breaking changes

- `currency`: Export telemetry over OTLP/HTTP instead of OTLP/gRPC, slim the image, and fix log record timestamps (#4399)
  `OTEL_EXPORTER_OTLP_ENDPOINT` for currency now points at the collector's HTTP
  port (4318). Conversion logs use `demo.exchange.from` and `demo.exchange.to`
  instead of `currency.from` and `currency.to`, and every log record now carries
  a timestamp instead of `1970-01-01`. The image shrinks from 127 MB to 67.6 MB.
- `frontend, collector`: Instrument the browser with `@opentelemetry/browser-sdk` and `@opentelemetry/browser-instrumentation` instead of assembling the web tracer by hand (#4329)
  `startBrowserSdk` now owns the tracer and logger providers, the propagators,
  the context manager and the OTLP/HTTP batch processors. The browser emits
  fetch, XHR and document load spans plus click, web vitals, error, console,
  navigation and timing events, matching the instrumentation set of the
  browser SDK sandbox. Events are exported to the new
  `PUBLIC_OTEL_EXPORTER_OTLP_LOGS_ENDPOINT`, which is proxied to the collector
  like the traces endpoint. `session.id` is now the browser SDK session,
  persisted in local storage and rotated on inactivity, and is propagated to
  the backend through baggage; `enduser.id` keeps the demo session user id. The
  Next.js server reads both from baggage with a `BaggageSpanProcessor`, so the
  server spans of a request carry the same session as the browser span that
  started it.
  The collector derives a log body and a severity text for the browser events,
  which carry an event name and attributes only, so they are readable in the
  logs UI.
  `auto-instrumentations-web`, `context-zone`, `exporter-trace-otlp-http`,
  `instrumentation` and `opentelemetry-browser-detector` are no longer frontend
  dependencies.
- `react-native-app`: Align the session attributes with the frontend and detect the app resource with a local React Native resource detector (#4443)
  `session.id` is now a telemetry session persisted in AsyncStorage and rotated
  after 30 minutes of inactivity or 4 hours, matching the frontend. The user id
  moves to `enduser.id`. Both are set on the app spans and propagated to the
  backend through baggage. The baggage is now set right before `fetch`, as the
  stack context manager dropped it across the `await` in `request`, so it never
  reached the frontend server spans.
  `reactNativeDetector` builds the resource from `react-native-device-info`
  and adds `device.manufacturer`, `device.model.identifier`,
  `device.model.name`, `os.type` and `os.build_id`. `os.name` now reports the
  system name, such as `iOS`, instead of `Platform.OS`.

### Enhancements

- `accounting`: Update to .NET 11. (#4290)
- `accounting`: Support Kafka clusters that require TLS and/or SASL authentication in accounting, via the optional `KAFKA_SECURITY_PROTOCOL`, `KAFKA_SASL_MECHANISM`, `KAFKA_SASL_USERNAME` and `KAFKA_SASL_PASSWORD` environment variables. (#4224)
- `ad`: Tune JVM memory settings (`-Xmx128m`, `-Xss512k`, `-XX:TieredStopAtLevel=1`, `MALLOC_ARENA_MAX=2`) so the service fits comfortably within its 300M container limit (#4457)
- `ad`: Configure the OpenTelemetry Java agent with a declarative configuration file shared with product-catalog (`otel-config.yml`) (#4434)
- `ad`: Log heap and pause time for manual GC, CPU load for the high CPU pattern, and ad count and duration per request (#4333)
- `agent`: Support configurable flagd protocol via `FLAGD_PROTOCOL=grpc|ofrep` (#4287)
  OFREP uses flagd's OFREP endpoint on `FLAGD_OFREP_PORT` (default 8016);
  gRPC remains the default on `FLAGD_PORT` (default 8013).
- `agent`: Emit estimated token usage telemetry when the agent replays VCR cassettes (#4283)
- `agent`: Remove OTLP export and analytics entries from the committed VCR cassettes, so that they only contain LLM chat requests. (#4477)
- `cart`: Configure cart in compose.yaml to export OTLP telemetry over http/protobuf (port 4318) using OTEL_EXPORTER_OTLP_ENDPOINT and OTEL_EXPORTER_OTLP_PROTOCOL. (#4286)
- `cart`: Update to .NET 11. (#4316, #4290)
- `cart`: Support connecting to a Valkey/Redis server that requires TLS or a password, via the optional `VALKEY_TLS` and `VALKEY_PASSWORD` environment variables. (#4215)
- `cart`: Add the `valkeyMemoryPressure` feature flag, which sets Valkey's `maxmemory` below its current usage so cart writes fail with OOM errors. (#4391)
  Valkey now writes its server log to the `valkey-data` volume, and the
  collector reads it with a new `file_log/valkey` receiver. The Valkey
  dashboard gains a row with cart AddItem requests by status, Valkey server
  logs and cart Valkey memory errors.
- `cart`: Enable nullable reference type analysis in the cart service and tests. (#4217)
- `checkout`: Support configurable flagd protocol via `FLAGD_PROTOCOL=grpc|ofrep` (#4287)
  OFREP uses flagd's OFREP endpoint on `FLAGD_OFREP_PORT` (default 8016);
  gRPC remains the default on `FLAGD_PORT` (default 8013).
- `checkout`: Support Kafka clusters that require TLS and/or SASL authentication in checkout, via the optional `KAFKA_SECURITY_PROTOCOL`, `KAFKA_SASL_MECHANISM`, `KAFKA_SASL_USERNAME` and `KAFKA_SASL_PASSWORD` environment variables. (#4224)
- `checkout`: Log order failures with error detail and ids, log order success summaries with ids and amounts, and log the Kafka producer queue state when the queue problem flag is on (#4333)
- `checkout`: Use otelc compile-time instrumentation instead of manual SDK initialization (#4034)
  The otelslog bridge is kept because otelc's log/slog instrumentation does
  not export logs over OTLP.
- `ci`: Add a sanity check that fails when a collector config layer drops a pipeline receiver, processor, or exporter set by an earlier layer. (#4148)
  The collector replaces arrays when merging `--config` files, so overlays must repeat
  earlier entries. otelcol-config-extras.yml is excluded because forks may replace lists there.
- `ci`: Skip the advanced CodeQL workflow in forks, where an org-enforced CodeQL default setup rejects its SARIF upload. (#4176)
- `ci`: Require a `.chloggen` fragment on every PR unless a maintainer or approver adds the `Skip Changelog` label. (#4153)
- `collector`: Enable the optional `redis.maxmemory`, `redis.role`, `redis.cmd.calls` and `redis.cmd.latency` metrics on the `redis` receiver that scrapes Valkey. (#4389)
  Also enables the `server.address` and `server.port` resource attributes,
  which identify the Valkey server each metric comes from.
- `collector`: Add the optional `OTEL_COLLECTOR_SELINUX_LABEL` setting for the collector's SELinux label. (#4225)
  Set it to `disable` in `.env.override` so the `docker_stats` receiver can read the Podman socket when running Podman on macOS.
- `collector, grafana`: Enable PostgreSQL query log events in the Collector and add query activity panels to the PostgreSQL Grafana dashboard. (#4064)
- `compose`: Switch default OTEL_EXPORTER_OTLP_ENDPOINT to OTLP/HTTP (:4318) and remove per-service overrides (#4286)
  Update `OTEL_EXPORTER_OTLP_ENDPOINT` in `.env` from `${OTEL_COLLECTOR_PORT_GRPC}`
  (4317) to `${OTEL_COLLECTOR_PORT_HTTP}` (4318), and simplify per-service
  `OTEL_EXPORTER_OTLP_ENDPOINT` entries in `compose.yaml`, `compose.full.yaml`,
  and `compose.agent.yaml` to OTEL_EXPORTER_OTLP_ENDPOINT.
- `email`: Support configurable flagd protocol via `FLAGD_PROTOCOL=grpc|ofrep` (#4287)
  OFREP uses flagd's OFREP endpoint on `FLAGD_OFREP_PORT` (default 8016);
  gRPC remains the default on `FLAGD_PORT` (default 8013).
- `fraud-detection`: Support Kafka clusters that require TLS and/or SASL authentication in fraud-detection, via optional environment variables. (#4224)
- `fraud-detection`: Log consumer processing delay, and topic, partition and offset per consumed record, and consumer poll errors (#4333)
- `fraud-detection`: Record order counts and product sales by currency in the existing order consumer. (#850)
- `frontend`: Export server-side telemetry over OTLP/HTTP instead of OTLP/gRPC (#4286)
  Switch `src/frontend/utils/telemetry/Instrumentation.js` from
  `@opentelemetry/exporter-*-otlp-grpc` to `@opentelemetry/exporter-*-otlp-proto`,
  and point `OTEL_EXPORTER_OTLP_ENDPOINT` for `frontend` in `compose.yaml` at the
  collector's HTTP port (4318).
- `frontend`: Add a `webInteractionSlowdown` feature flag that makes a stand-in analytics tag block the main thread on every click, degrading Interaction to Next Paint (INP). (#4320)
- `frontend-proxy`: Export Envoy traces and access logs over OTLP/HTTP instead of OTLP/gRPC (#4286)
  Switch the OpenTelemetry tracer and access logger in
  `src/frontend-proxy/envoy.tmpl.yaml` from `grpc_service` to `http_service`
  targeting the `opentelemetry_collector_http` cluster (`:4318`), and remove
  the unused `opentelemetry_collector_grpc` cluster (moving the `&dns_resolver`
  anchor onto `opentelemetry_collector_http`).
- `grafana`: Add metric cardinality overflow discovery and a cart-service reproduction scenario. (#4087)
  The Self-Observability dashboard shows services and metric series with overflow
  points in the selected time range. Enable cartMetricCardinalityOverflow to add
  trace IDs to the cart retrieval latency histogram and trigger SDK cardinality overflow.
- `grafana`: Add a Valkey dashboard showing commands, per-command latency, keyspace, memory, clients, network and CPU metrics from the collector's `redis` receiver. (#4389)
  Prometheus now promotes the `server.address` and `server.port` resource
  attributes, so the dashboard can filter by Valkey server.
- `load-generator`: Export telemetry over OTLP/HTTP instead of OTLP/gRPC (#4286)
  Switch `locustfile.py` from `opentelemetry.exporter.otlp.proto.grpc` to
  `opentelemetry.exporter.otlp.proto.http`, remove the `grpc.experimental.gevent`
  workaround and `grpcio` dependency, and point `OTEL_EXPORTER_OTLP_ENDPOINT`
  for `load-generator` in `compose.yaml` at the collector's HTTP port (4318).
- `payment`: Revert depending on the OpenTelemetry API only. The payment service installs the OpenTelemetry SDK from npm again, instead of copying in the OpenTelemetry Operator's auto-instrumentation, and exports logs through `pino-opentelemetry-transport`. (#4264)
- `payment`: Support configurable flagd protocol via `FLAGD_PROTOCOL=grpc|ofrep` (#4287)
  OFREP uses flagd's OFREP endpoint on `FLAGD_OFREP_PORT` (default 8016);
  gRPC remains the default on `FLAGD_PORT` (default 8013).
- `payment`: Export payment telemetry over OTLP/HTTP in Docker Compose. (#4286)
- `payment`: Run the payment service with a read-only root filesystem and a tmpfs mounted at /tmp in Docker Compose (#1731)
- `product-catalog`: Configure the OpenTelemetry SDK manually instead of using declarative configuration (#4435)
- `product-catalog`: Support configurable flagd protocol via `FLAGD_PROTOCOL=grpc|ofrep` (#4287)
  OFREP uses flagd's OFREP endpoint on `FLAGD_OFREP_PORT` (default 8016);
  gRPC remains the default on `FLAGD_PORT` (default 8013).
- `product-catalog`: Log product lookup failures, not-found products, lock contention with database-style error text, slow catalog.products query warnings and successful list, search and lookup results (#4333)
- `product-catalog`: Switch the OTLP exporters in the shared `otel-config.yml` to HTTP (#4437)
- `recommendation`: Rewrite the recommendation service in Java with Spring Boot 4, instrumented with the OpenTelemetry Spring Boot starter to show an alternative to the Java agent, which stays the default. (#1368)
- `shipping`: Log shipping quotes, tracking ids and the configured international shipping delay (#4333)

### Bug fixes

- `accounting`: Mask the values of environment variables that can hold credentials (such as `OTEL_EXPORTER_OTLP_HEADERS`) when the accounting service prints its environment at startup. (#4223)
- `ad, fraud-detection`: Patch CVE-2026-108106 (snappy-java), CVE-2026-106451 (lz4-java) and CVE-2026-110879 (jackson-databind) by pinning fixed versions. (#4461)
- `agent`: Stop VCR from recording and replaying tool calls and OTLP exports when `USE_VCR=True`, so that only chat requests are served from the cassette. (#4476)
- `agent`: Fix memory growth with every request when `USE_VCR=True` by serializing the VCR cassette scope so concurrent requests no longer leave stale patches behind. (#4218)
- `agent`: Fix the agent's cart and checkout tools. `get_cart` now returns the user's cart, the `checkout` tool documents the `userId` request key, and `checkout` accepts the order as a JSON string. (#4144, #4145, #4146)
- `cart`: Set the cart listen port via ASPNETCORE_HTTP_PORTS instead of ASPNETCORE_URLS so it stops emitting a scalar `http` log attribute that broke OpenSearch log ingestion (#4012)
  ASPNETCORE_URLS overrode the framework default HTTP_PORTS, so Kestrel logged
  an "Overriding HTTP_PORTS" warning whose "{http}" template field became a
  scalar `http` log attribute. In OpenSearch ss4o storage that mapped
  attributes.http as text, after which frontend logs carrying the semconv
  http.request.method attribute were rejected with a mapper_parsing_exception,
  dropping the frontend logs and failing the Telemetry Tests. The telemetry
  trace tests are also ported to the Jaeger v3 query API, since the Jaeger
  2.21 bump removed the legacy /api/services and /api/traces endpoints.
- `checkout`: Close the temporary gRPC client created when the `paymentUnreachable` flag is enabled, so it no longer leaks a connection on every order. (#4107)
- `collector`: Add the `prometheus/ad` receiver to the full collector config so the ad service's `demo_ad_served_total` metric is scraped whenever the full or observability config layers are active. (#4121)
  The collector replaces arrays when merging `--config` layers, so
  otelcol-config-full.yml must repeat every receiver from otelcol-config.yml. It omitted
  prometheus/ad, which the base config both defines and uses, silently disabling the ad
  Prometheus scrape in the default `make start` (and any configuration layering
  compose.full.yaml or compose.observability.yaml).
- `email`: Fix the `emailMemoryLeak` feature flag, which always resolved to its default (#4466)
  The Ruby flagd provider does not support `fetch_number_value` and returned the
  default (0), so the flag had no effect. Use `fetch_integer_value` instead.
- `fraud-detection`: Run the fraud detection Gradle tests during the Docker image build (#4343)
- `frontend`: Reduce layout shift on the product page while the product loads (#4289)
- `frontend`: Show the correct quantity in the cart page dropdown when a product's quantity is greater than 10. (#4522)
- `frontend`: Send whole product ids from `/api/recommendations` to the recommendation service instead of one character per element, and drop the service's workaround for it. (#4462)
- `frontend`: Complete the response with an explicit 405 for unsupported methods on the `/api/cart`, `/api/currency` and `/api/shipping` routes instead of leaving the request open. (#4160)
- `frontend`: Bump Node.js build images to 26.12.1 and the runtime image to Node 24.22.1 for the October 2026 Node.js security releases (#4187)
  Node 25 (frontend, frontend genproto) is end-of-life. The frontend runtime
  image (distroless nodejs24) now runs Node 24.22.1, which includes the
  October 2026 Node.js security fixes.
- `frontend-proxy`: Enable WebSocket upgrades on the Grafana route so Grafana Live works behind the frontend proxy. (#4260)
  Without this, browsers fail to connect to `/grafana/api/live/ws`.
- `load-generator`: Bind Locust's web UI to "::" when IPV6_ENABLED is true, fixing frontend-proxy access to /loadgen on IPv6-enabled networks (#4053)
- `load-generator`: Fix log records being exported twice by letting `LoggingInstrumentor` install the only OpenTelemetry log handler (#4432)
- `opensearch`: Reduce native memory usage by capping glibc malloc arenas and the JVM processor count, so OpenSearch no longer runs at ~96% of its memory limit (#4459)
- `opensearch`: Use the official Docker Hub OpenSearch image as the base image instead of Amazon ECR Public. (#4051)
- `payment`: Move the runtime image to distroless nodejs24 (Node 24.22.1) and bump the build image to 26.12.1 for the October 2026 Node.js security releases (#4189)
  No distroless nodejs22 build with the Node 22.23.4 fix is published, so the
  runtime moves to the nodejs24 line, as the frontend already uses.
- `payment`: Load the auto-instrumentation through the image `CMD` instead of `NODE_OPTIONS`, so the healthcheck no longer boots the SDK and causes memory thrashing and high block I/O. (#4454)
- `payment`: Set the flagd provider once at startup instead of on every charge request, so the first charge no longer fails when flagd is unavailable. (#4226)
- `react-native-app`: Patch CVE-2026-124078 (plist) by pinning fixed versions. (#4509)
- `recommendation`: Bound catalog calls with a configurable deadline so unresponsive catalogs do not hold requests open indefinitely. (#4232)

## 3.1.0

### Breaking changes

- `currency`: Bump `opentelemetry-cpp` to 1.28.0 and migrate the RPC span attributes it deprecates to the current semantic conventions (#3967)
  `rpc.system` is replaced by `rpc.system.name`, `rpc.service` is folded into a
  fully-qualified `rpc.method` (for example `oteldemo.CurrencyService/Convert`),
  and the integer `rpc.grpc.status_code` is replaced by the string
  `rpc.response.status_code`.

### Enhancements

- `agent`: Add aiSlowResponse and aiRunawayAgent feature flags to simulate LLM latency degradation and a runaway/looping agent (#3933)
- `cart`: Report health to the demo's OpAMP server when running with the observability stack (#3656)
- `chatbot`: Report health to the demo's OpAMP server when running with the agentic and observability stacks (#3808)
- `checkout, product-catalog`: Enable Go SDK self-observability metrics. (#3936)
- `checkout, product-catalog`: Bump `go.opentelemetry.io/contrib` to the v1.46.0/v0.71.0 release line, picking up otelgrpc recording `error.type` on RPC duration metrics for failed calls (#3901)
- `collector`: Add a data redaction/deletion example: delete, hash, and partially mask sensitive attributes with the transform processor, plus a documented redaction-processor fallback (#3662)
- `collector`: Gate raw PII emission (`user.email`, `demo.payment.card_number`, `demo.payment.card_cvv`) behind the new `emitRawPii` feature flag (off by default) in checkout/payment, and layer the purpose-built `redaction` processor alongside `transform/redact_sensitive_data` as a key-name safety net (#3867)
- `docker`: Add environment terms to `compose.yaml` to allow OTEL_EXPORTER_OTLP_METRICS_DEFAULT_HISTOGRAM_AGGREGATION to be overridden by .env.override. (#3961)
- `flagd-ui`: Add a scheduler that periodically activates randomly picked feature flags for a random duration, so failure scenarios appear and disappear on their own without external tooling (#2375)
  Configurable interval, minimum and maximum hold duration, how many flags run
  at once, per variant flag selection, and an optional seed for reproducible
  patterns.
- `grafana`: Show service names in the event volume table. (#3937)
- `grafana`: Add SDK processor throughput panels to the self-observability dashboard. (#3935)
- `load-generator`: Revert #3564: replace k6 with the pre-k6 Locust-based load generator, removing the now-unused `loadGeneratorTraffic` and `loadGeneratorVUs` feature flags along with it (#3873)
- `payment`: Add `error.type` attribute to error spans in `charge.js` and `index.js` to align with OpenTelemetry Semantic Conventions for errors (#3758)
- `product-catalog`: Add productCatalogLockContention flag to simulate database lock contention (#3930)
- `product-catalog`: Report health to the demo's OpAMP server when running with the observability stack. (#3807)
- `python`: Enable SDK self-observability metrics for the agent, chatbot, load-generator, MCP, and recommendation services (#3932)
- `repo`: Manage the changelog with per-PR `.chloggen` fragment files (chloggen) instead of hand-editing the shared `CHANGELOG.md` Unreleased section, eliminating changelog merge conflicts (#3926)
  Contributors now run `make chlog-new` to add a fragment; fragments are folded
  into CHANGELOG.md at release time with `make chlog-update VERSION=x.x.x`. See
  CONTRIBUTING.md for the workflow.

### Bug fixes

- `checkout`: Bound order confirmation email requests so an unavailable email service cannot block orders until the caller deadline. (#3879)
- `checkout`: Fix synchronous srv.Serve call blocking signal handler registration, enabling graceful SIGTERM shutdown and preventing OpenTelemetry telemetry drops. (#3865)
- `payment`: Fix gRPC server not starting by calling `server.start()` after `bindAsnc()` (#3844)
  The server bound to the port but was never started to accept connections,
  causing the service to fail its health checks.
- `podman`: This work updates all dockerfiles to make them compatible with podman build (#3880)
  Podman's buildah is stricter compared to Dockers buildkit. For example using EXPOSE
  in Dockerfiles without specifying a ARG will work fine in Docker but in Podman this fails.

- `recommendation`: Align the recommendation request metric unit with its telemetry schema. (#3615)
  Change the emitted `demo.recommendation.requests` unit from
  `recommendations` to `{recommendation}`.
- `react-native-app`: Fix `SessionGateway.setSessionValue` to await `getSession()`, preventing stored session corruption and loss of `userId` (#3765)
- `react-native-app`: Catch errors from `placeOrder` in the Cart screen and show an error toast so payment failures are visible to the user instead of being silently dropped (#3760)
- `react-native-app`: Render missing `City` and `State` input fields in `CheckoutForm` (#3754)
- `shipping`: Fix floating-point truncation in `create_quote_from_float` and add two-digit zero padding to `fmt::Display for Quote` (#3877)

## 3.0.0

* [react-native-app] Fix `ProductCard` price calculation where `nanos` was
  divided by `100_000_000` (1e8) instead of `1_000_000_000` (1e9), inflating
  the displayed price
  ([#3751](https://github.com/open-telemetry/opentelemetry-demo/issues/3751))
* [agentic] Move agent, chatbot and mcp to OTLP http exporter
  ([#3745](https://github.com/open-telemetry/opentelemetry-demo/pull/3745))
* [payment] Fix `demo.payment.amount` telemetry attribute throwing a TypeError
  at runtime. `Money.units` is an `int64` proto field decoded by
  `@grpc/proto-loader` as a `Long` object, not a JS number. Adding a `Long` to
  a float still returns a `Long`, which has no `.toFixed()` method. Wrap
  `amount.units` in `Number()` before the arithmetic so `.toFixed(2)` works
  correctly
  ([#3747](https://github.com/open-telemetry/opentelemetry-demo/issues/3747))
* [currency] Guard the `VERSION` environment variable lookup against `nullptr`:
  constructing a `std::string` directly from `std::getenv("VERSION")` crashes
  when the variable is unset, so fall back to `"unknown"` instead
  ([#3743](https://github.com/open-telemetry/opentelemetry-demo/pull/3743))
* [checkout] Fix `demo.shipping.amount` and `demo.order.amount` telemetry
  always dropping the cents. `Money.nanos` is billionths of a unit, so
  dividing by `1_000_000_000` is integer division of a value that never
  reaches that divisor, always producing `0`; divide by `10_000_000` instead
  to get the cents component
  ([#3742](https://github.com/open-telemetry/opentelemetry-demo/issues/3742))
* [react-native-app] Use `getUniqueIdSync()` instead of `getDeviceId()` to
  populate the `device.id` resource attribute. `getDeviceId()` returns the
  hardware/model identifier (e.g. `iPhone13,4`), which is the same for every
  physical unit of that model, so `device.id` was identical across different
  devices instead of uniquely identifying each one
  ([#3722](https://github.com/open-telemetry/opentelemetry-demo/issues/3722))
* [currency] Fix `IPV6_ENABLED` check comparing a `const char*` pointer
  against a string literal instead of the string's contents, so the check
  was always false and the service could never bind to `[::]`
  ([#3735](https://github.com/open-telemetry/opentelemetry-demo/issues/3735))
* [kafka] Add `KAFKA_TOPIC` environment variable to configure the Kafka topic
  name used by `checkout`, `accounting`, and `fraud-detection`, defaulting to
  `orders` to preserve existing behavior
* [grafana] Add service, EventName, and severity filters to the "Events by Name"
  dashboard.
* [flagd-ui] Fix invalid `-4` Tailwind class on the flag description text in
  the dashboard. `-4` has no matching utility and is dropped during the
  build, so the description ended up with no bottom margin; replaced with
  `mb-4` to match the flag name above it
  ([#3715](https://github.com/open-telemetry/opentelemetry-demo/issues/3715))
* [flagd-ui] Navigate between the `Basic` and `Advanced` tabs with LiveView
  navigation instead of plain links. The plain links triggered a full page
  reload, which tore down the LiveView WebSocket and produced a trace
  containing a span with a `connection termination` error
  ([#2588](https://github.com/open-telemetry/opentelemetry-demo/issues/2588))
* [docs] Document the `telemetry-schema` Weaver registry in `AGENTS.md`, so
  that new instrumentation reuses existing attributes and defines new ones in
  the schema
  ([#3248](https://github.com/open-telemetry/opentelemetry-demo/issues/3248))
* [grafana] Add an "Events by Name" dashboard that shows Event volume by
  OpenTelemetry `EventName` (top events and volume over time). A log record
  with an `EventName` is an OpenTelemetry Event.
  ([#3691](https://github.com/open-telemetry/opentelemetry-demo/pull/3691))
* [frontend] Add custom `404` and `500` error pages. Without them, `_app.tsx`'s
  custom `getInitialProps` disables Next.js's automatic static optimization
  for the built-in error pages too, so a server-side error crashes with
  `Cannot find module for page: /500` instead of showing an error page
  ([#2144](https://github.com/open-telemetry/opentelemetry-demo/issues/2144))
* [opamp-server] Bump `OPAMP_GO_REF` to pick up example-server UI improvements
  from `opamp-go` (improved agent list, agent uptime on the agent page, and
  startup logging of the OpAMP/admin UI addresses).
  ([#3685](https://github.com/open-telemetry/opentelemetry-demo/pull/3685))
* [compose] Run `checkout`, `product-catalog`, and `shipping` with a
  read-only root filesystem (`read_only: true` plus a `/tmp` tmpfs mount),
  for container platforms that prohibit writable root filesystems. Limited
  to these three services for now since they're the ones verified to have
  no runtime file writes of their own; other services write files at
  startup and need dedicated tmpfs mounts before they can be switched over
  ([#1731](https://github.com/open-telemetry/opentelemetry-demo/issues/1731))
* [llm] Increase `llm` service memory limit from 50M to 100M to prevent a
  startup restart loop caused by the container exceeding its memory limit
  ([#2944](https://github.com/open-telemetry/opentelemetry-demo/issues/2944))
* [telemetry-docs] Add a new service to provide telemetry documentation based
  on Weaver
  ([#2794](https://github.com/open-telemetry/opentelemetry-demo/pull/2794))
* [accounting] fix memory leak with dbcontext
  ([#2876](https://github.com/open-telemetry/opentelemetry-demo/pull/2876))
* [chore] Upgrade OTel Collector to v0.145.0 with :warning: breaking change:
  OTLP exporters renamed from `otlp` to `otlp_grpc/jaeger` and from
  `otlphttp/prometheus` to `otlp_http/prometheus`
  [#2942](https://github.com/open-telemetry/opentelemetry-demo/pull/2942)
* [collector] Use the
  [`set_semconv_span_name()`](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor#set_semconv_span_name)
  function to better handle the next.js issue
  [High-cardinality HTTP span names #54694](https://github.com/vercel/next.js/issues/54694)
  [#2942](https://github.com/open-telemetry/opentelemetry-demo/pull/2942)
* add `main` tagged images, drop date suffix for `nightly`
  ([#2994](https://github.com/open-telemetry/opentelemetry-demo/pull/2994))
* [docker] fix `docker-compose.minimal.yml` to be able to run by adding missing
  postgresql service, environment variables, and dependencies
  ([#3004](https://github.com/open-telemetry/opentelemetry-demo/pull/3004))
* [chore] Bump dependent image versions to latest releases
  ([#3005](https://github.com/open-telemetry/opentelemetry-demo/pull/3005))
* [flagd-ui] fix memory issue with BEAM-VM, this reduces flagd-ui memory
  usage from 2.3GB to 228Mi
  [#3022](https://github.com/open-telemetry/opentelemetry-demo/pull/3022)
* [ad] and [fraud-detection] Service JVM heap set to 200m for ad service and
  180m for fraud-detection to prevent large heap size that causes
  OOMKills with k8s.
  ([#3105](https://github.com/open-telemetry/opentelemetry-demo/pull/3105))
* [postgresql] More realistic PostgreSQL setup: replace generic `root`/`otelu` users
  and `otel` database with dedicated `astronomy_db` owned by `astronomy_user`;
  add `monitoring_user` with `pg_monitor` role for the OTel Collector receiver;
  enable `pg_stat_statements` on all databases; rename Compose service and
  container to `astronomy-db`
  ([#3153](https://github.com/open-telemetry/opentelemetry-demo/pull/3153))
* [product-catalog] Enrich DB spans and metrics with `server.address` and `server.port`
  attributes extracted from the DSN via `otelsql.AttributesFromDSN`
  ([#3154](https://github.com/open-telemetry/opentelemetry-demo/pull/3154))
* [otelcollector] add kafkametricsreceiver
  ([#3158](https://github.com/open-telemetry/opentelemetry-demo/pull/3158))
* [load-generator] Wait for Roof Binoculars image to load in web tasks, and fix
  task failures due to missing `tracer` attribute
  ([#3171](https://github.com/open-telemetry/opentelemetry-demo/pull/3171))
* [docker] Refactor Docker Compose to use layered `-f` files with `start`,
  `start-minimal`, `start-no-o11y`, and `start-minimal-no-o11y` make targets
  ([#3229](https://github.com/open-telemetry/opentelemetry-demo/pull/3229))
* [kubernetes] Removed generated Kubernetes manifests in favor of docs
  ([#3236](https://github.com/open-telemetry/opentelemetry-demo/pull/3236))
* [cart] Swap the deprecated `OpenFeature.Contrib.Providers.Flagd` package
  provider with the new `OpenFeature.Providers.Flagd` package.
  ([#3247](https://github.com/open-telemetry/opentelemetry-demo/pull/3247))
* [recommendation] Fix `recommendationCacheFailure` feature flag by
  using `ListProducts` instead of `GetProduct`
  ([#3260](https://github.com/open-telemetry/opentelemetry-demo/pull/3260))
* [payment] Fix `charge` span lifecycle and exception attribution: wrap charge
  logic in `try/catch/finally` to ensure the span is always ended, record
  exceptions on the `charge` span where they originate, and remove duplicate
  `recordException` from the gRPC handler
  ([#3276](https://github.com/open-telemetry/opentelemetry-demo/pull/3276))
* [frontend] fix: handle undefined product images across multiple components
  ([#3291](https://github.com/open-telemetry/opentelemetry-demo/pull/3291))
* [grafana] Bump Grafana image to 13.0.1 and provision the
  `grafana-default-email` contact point explicitly, since Grafana no longer
  auto-seeds it (removed in 12.4+)
* [react-native-app] Update to Expo 55.0.16
  ([#3296](https://github.com/open-telemetry/opentelemetry-demo/pull/3296))
* [docker] Podman doesn't support the tag feature of docker logs,
  for the otel-demo to support podman we need to remove the tag from docker logs.
  [#3304](https://github.com/open-telemetry/opentelemetry-demo/pull/3304)
* [podman] Add podman support to run the demo. The makefile has been updated
  to detect what container runtime is installed.
  [#3307](https://github.com/open-telemetry/opentelemetry-demo/pull/3307)
* [frontend] fix: handle corrupted session data in localStorage
  ([#3313](https://github.com/open-telemetry/opentelemetry-demo/pull/3313))
* [collector] Add `transform/sanitize_logs` processor to work around
  `otelcol.signal` scope attribute conflict with `otelcol.signal.output`
  that causes OpenSearch/Elasticsearch mapping failures
  ([#3321](https://github.com/open-telemetry/opentelemetry-demo/pull/3321))
* [profiling] Add profiling and use firepit as the backend to ingest profiles.
  This allows us to view profiles in the firepit webui.
  [#3333](https://github.com/open-telemetry/opentelemetry-demo/pull/3333)
* [shipping] Add `intlShippingSlowdown` integer feature flag to delay
  international (non-US) shipments by N seconds via flagd with OpenTelemetry tracing
  ([#3354](https://github.com/open-telemetry/opentelemetry-demo/issues/3354))
* [telemetry] Rename the product identifier telemetry attribute from
  `app.product.id` to `demo.product.id` across cart, product-catalog,
  product-reviews, telemetry schema, and trace tests.
  ([#3355](https://github.com/open-telemetry/opentelemetry-demo/pull/3355))
* [testing] Add telemetry sanity tests to validate end-to-end observability
  pipeline, including service-to-service edge verification via Jaeger trace walks
  ([#3356](https://github.com/open-telemetry/opentelemetry-demo/pull/3356))
* [frontend,ad,payment] Propagate `enduser.id` as a span attribute on all
  browser spans via `SessionIdProcessor`, forward it via W3C Baggage on
  outgoing API requests through the ApiGateway proxy, and extract it in the
  ad and payment backend services to stamp their own spans
  ([#3366](https://github.com/open-telemetry/opentelemetry-demo/pull/3366))
* [telemetry] Rename the product name telemetry attribute from
  `app.product.name` to `demo.product.name` across product-catalog and
  telemetry schema.
  ([#3370](https://github.com/open-telemetry/opentelemetry-demo/pull/3370))
* [telemetry] Rename the product quantity telemetry attribute from
  `app.product.quantity` to `demo.product.quantity` across cart and
  telemetry schema.
  ([#3371](https://github.com/open-telemetry/opentelemetry-demo/pull/3371))
* [telemetry] Rename the product review question telemetry attribute from
  `app.product.question` to `demo.product.review.question` across
  product-reviews and telemetry schema.
  ([#3372](https://github.com/open-telemetry/opentelemetry-demo/pull/3372))
* [telemetry] Rename product count telemetry attributes from
  `app.products.count` to `demo.product.count` and from
  `app.products_recommended.count` to `demo.product.recommended.count` across
  recommendation, telemetry schema, and trace tests.
  ([#3374](https://github.com/open-telemetry/opentelemetry-demo/pull/3374))
* [telemetry] Rename product filtering, search, and review telemetry attributes:
  `app.filtered_products.count` to `demo.product.filtered.count`,
  `app.filtered_products.list` to `demo.product.filtered.list`,
  `app.products_search.count` to `demo.product.search.count`,
  `app.product_reviews.count` to `demo.product.review.count`, and
  `app.product_reviews.average_score` to `demo.product.review.average_score`
  across product-catalog, product-reviews, recommendation, telemetry schema,
  and trace tests.
  ([#3376](https://github.com/open-telemetry/opentelemetry-demo/pull/3376))
* [telemetry] Rename advertising telemetry attributes:
  `app.ads.category` to `demo.ad.category`,
  `app.ads.count` to `demo.ad.count`,
  `app.ads.contextKeys` to `demo.ad.context_keys`,
  `app.ads.contextKeys.count` to `demo.ad.context_keys.count`,
  `app.ads.ad_request_type` to `demo.ad.request_type`, and
  `app.ads.ad_response_type` to `demo.ad.response_type` across ad,
  product-catalog, product-reviews, recommendation, telemetry schema, and trace
  tests.
  ([#3387](https://github.com/open-telemetry/opentelemetry-demo/pull/3387))
* [ad] Expose a Prometheus `/metrics` endpoint (default port `9465`) using the
  Prometheus Java client library, with a custom counter
  `demo_ad_served_total{category}`, and scrape it from the OTel Collector via a
  new `prometheus/ad` receiver to demo bridging non-OTel custom metrics into an
  OpenTelemetry pipeline.
  ([#3388](https://github.com/open-telemetry/opentelemetry-demo/pull/3388))
* [telemetry] Rename order and cart telemetry attributes:
  `app.order.id` to `demo.order.id`,
  `app.order.amount` to `demo.order.amount`,
  `app.order.items.count` to `demo.order.items.count`, and
  `app.cart.items.count` to `demo.cart.items.count` across cart, checkout,
  email, telemetry schema, and trace tests.
  ([#3389](https://github.com/open-telemetry/opentelemetry-demo/pull/3389))
* [telemetry] Rename payment telemetry attributes:
  `app.payment.amount` to `demo.payment.amount`,
  `app.payment.card_type` to `demo.payment.card_type`,
  `app.payment.card_valid` to `demo.payment.card_valid`,
  `app.payment.charged` to `demo.payment.charged`,
  `app.payment.transaction.id` to `demo.payment.transaction.id`, and
  `app.payment.currency` to `demo.payment.currency` across checkout, payment,
  and telemetry schema.
  ([#3390](https://github.com/open-telemetry/opentelemetry-demo/pull/3390))
* [telemetry] Rename shipping and quote telemetry attributes:
  `app.shipping.amount` to `demo.shipping.amount`,
  `app.shipping.cost.total` to `demo.shipping.cost.total`,
  `app.shipping.items_count` to `demo.shipping.items_count`,
  `app.shipping.tracking.id` to `demo.shipping.tracking.id`,
  `app.quote.items.count` to `demo.shipping.quote.items_count`, and
  `app.quote.cost.total` to `demo.shipping.quote.cost.total` across checkout,
  quote, shipping, and telemetry schema.
  ([#3391](https://github.com/open-telemetry/opentelemetry-demo/pull/3391))
* [telemetry] Rename exchange, user context, recommendation, notification, and
  synthetic-request telemetry attributes and metrics:
  `app.currency.conversion.from` to `demo.exchange.from`,
  `app.currency.conversion.to` to `demo.exchange.to`,
  `app.user.id` to the semconv `user.id` (removed from the demo schema),
  `app.user.currency` to `demo.user_context.selected_currency`,
  `app.loyalty.level` to `demo.user_context.loyalty_level`,
  `app.recommendation.cache_enabled` to `demo.feature_flag.recommendation_cache`,
  `app.cache_hit` to `demo.recommendation.cache_hit`,
  `app_recommendations_counter` to `demo.recommendation.requests`,
  `app.email.recipient` to `demo.notification.recipient`,
  `app.confirmation.counter` to `demo.notification.confirmations`, and
  `app.synthetic_request` to `demo.synthetic_request` across currency,
  checkout, recommendation, email, load-generator, frontend, and telemetry
  schema.
  ([#3393](https://github.com/open-telemetry/opentelemetry-demo/pull/3393))
* [AI Agents] Added guidance for AI Agents
  ([#3404](https://github.com/open-telemetry/opentelemetry-demo/pull/3404))
* [collector] Add resource attributes to `resourcedetection/processor` and
  updated Grafana dashboards.
  ([#3417](https://github.com/open-telemetry/opentelemetry-demo/pull/3417))
* [make] Fix `SERVICE=` alias for `build`, `restart`, and `redeploy` targets
  so the documented uppercase form actually dispatches to a single service,
  and clean up the no-arg error message that was being mangled by backticks.
  ([#3422](https://github.com/open-telemetry/opentelemetry-demo/pull/3422))
* [telemetry] Clean up remaining demo telemetry naming leftovers from
  [#3267](https://github.com/open-telemetry/opentelemetry-demo/issues/3267):
  document Ad service metric `demo.ad.requests`, rename the shipping items
  metric to `demo.shipping.items_shipped`, and replace the `currency_code`
  attribute on `demo.exchange.conversions` with `demo.exchange.to`.
  ([#3435](https://github.com/open-telemetry/opentelemetry-demo/pull/3435))
* [grafana] Update the cart exemplars dashboard to use the renamed
  `demo_cart_*` Prometheus metrics.
  ([#3436](https://github.com/open-telemetry/opentelemetry-demo/pull/3436))
* [telemetry-docs] Fix the `attr_category` macro in the service template
  (`service.md.j2`) to bucket attributes by their current `demo.*` prefixes
  instead of the old `app.*` ones.
  ([#3440](https://github.com/open-telemetry/opentelemetry-demo/pull/3440))
* [telemetry-schema] Move ad attributes into a dedicated schema domain.
  ([#3454](https://github.com/open-telemetry/opentelemetry-demo/pull/3454))
* [agent] Add Agent, MCP and ChatBot to Otel Demo application.
  Agent - Langgraph ReAct agent which can accept user requests then with the
  help of LLM call, it identifies the right set of tools. Agent also has an
  LLM response caching feature.
  MCP - Agent can be configured to use MCP tools or native langgraph tools to
  interact with demo application.
  Chatbot - facilitates an interactive UI for users to send requests to agent.
  ([#3455](https://github.com/open-telemetry/opentelemetry-demo/pull/3455))
* [telemetry-schema] Split exchange, feature flag, recommendation, and request
  attributes into dedicated schema domains.
  ([#3482](https://github.com/open-telemetry/opentelemetry-demo/pull/3482))
* [telemetry] Split cart and payment attributes out of the order telemetry
  schema into their own domain files.
  ([#3484](https://github.com/open-telemetry/opentelemetry-demo/pull/3484))
* [payment] Replace manual SDK initialization with zero-code instrumentation
  via `NODE_OPTIONS=--require @opentelemetry/auto-instrumentations-node/register`
  ([#3486](https://github.com/open-telemetry/opentelemetry-demo/pull/3486))
* [chore] Add health check to services
  ([#3487](https://github.com/open-telemetry/opentelemetry-demo/pull/3487))
* [testing] Telemetry tests now build the PR's images and share them across the
  full/minimal jobs via an artifact (instead of pulling released images), wait
  for the traces, metrics, and logs backends during warmup to avoid per-test
  timeouts, and cap the test step at 15 minutes
  ([#3498](https://github.com/open-telemetry/opentelemetry-demo/pull/3498))
* [fraud-detection] fix gRPC service files dropped from the shadow jar by
  setting `duplicatesStrategy` to `INCLUDE`, restoring the DNS name resolver
  registration needed to connect to flagd
  ([#3501](https://github.com/open-telemetry/opentelemetry-demo/pull/3501))
* [testing] Telemetry test warmup now drives a few real checkouts through the
  frontend so low-frequency services (`email`, `quote`) that only emit on the
  checkout path produce telemetry deterministically, instead of depending on the
  load generator's ~6% checkout task weight landing inside the test window
  ([#3505](https://github.com/open-telemetry/opentelemetry-demo/pull/3505))
* [fraud-detection] Set the Kafka consumer `auto.offset.reset` to `earliest` so
  it processes `orders` produced before its consumer group finished joining,
  matching the accounting consumer. Previously the Kafka default of `latest`
  silently dropped those orders, so fraud-detection could emit no telemetry on a
  quiet or cold start
  ([#3505](https://github.com/open-telemetry/opentelemetry-demo/pull/3505))
* [frontend] Fix cart page showing unit price instead of line total; add
  per-item quantity selector so users can change quantities directly in the
  cart, with each row now displaying both the unit price and the line total
  (unit price * quantity)
  ([#3521](https://github.com/open-telemetry/opentelemetry-demo/pull/3521))
* [cart,accounting] Use source-generated logging with EventName
  ([#3559](https://github.com/open-telemetry/opentelemetry-demo/pull/3559))
* [load-generator] Replace Locust with k6, using a custom `xk6-otel`
  extension for OTel trace/log/metric correlation and k6's built-in browser
  module for browser-driven traffic
  ([#3564](https://github.com/open-telemetry/opentelemetry-demo/pull/3564))
* [load-generator] Add a `loadGeneratorTraffic` feature flag that pauses
  all synthetic traffic when turned off, resuming when toggled back on
  ([#3564](https://github.com/open-telemetry/opentelemetry-demo/pull/3564))
* [load-generator] Add a `loadGeneratorVUs` feature flag to control HTTP
  scenario concurrency. k6 v2 can't resize a running test's VU pool, so an
  entrypoint.sh wrapper restarts k6 with the new VU count whenever the flag
  changes
  ([#3564](https://github.com/open-telemetry/opentelemetry-demo/pull/3564))
* [opamp] Add an OpAMP server and configure the Collector to report status,
  version, attributes, and effective configuration through the OpAMP extension
  ([#3566](https://github.com/open-telemetry/opentelemetry-demo/pull/3566))
* [cleanup] Remove loadgen traffic to product reviews
  ([#3567](https://github.com/open-telemetry/opentelemetry-demo/pull/3567))
* [cleanup] Remove product reviews from frontend
  ([#3568](https://github.com/open-telemetry/opentelemetry-demo/pull/3568))
* [frontend-proxy] Pass `CHATBOT_HOST`/`CHATBOT_PORT` to the frontend-proxy in
  the base compose file. The chatbot upstream cluster lives in the base
  `envoy.tmpl.yaml` and `envsubst` runs in-container, so without these vars the
  proxy rendered an empty chatbot address and failed Envoy bootstrap validation
  whenever the agent stack was not layered on
  ([#3570](https://github.com/open-telemetry/opentelemetry-demo/pull/3570))
* fix(frontend-proxy): remove deprecated Envoy options and restore
  service.namespace resource attribute
  ([#3573](https://github.com/open-telemetry/opentelemetry-demo/pull/3573))
* [frontend-proxy] Use the asynchronous c-ares DNS resolver for Envoy upstream
  clusters instead of the blocking `getaddrinfo` resolver. With `getaddrinfo`, a
  slow or unanswered DNS lookup for an upstream that is not running (e.g. the
  `chatbot` or `profiles`/firepit clusters when the agent and profiling stacks
  are not layered on) blocked cluster warming, so Envoy never finished
  initializing its listener and the proxy never became healthy. c-ares resolves
  off the main thread, so the listener binds immediately regardless of upstream
  DNS state
  ([#3573](https://github.com/open-telemetry/opentelemetry-demo/pull/3573))
* [shipping] Add host resource detection to enrich SDK resource metadata
  ([#3581](https://github.com/open-telemetry/opentelemetry-demo/pull/3581))
* [frontend] Avoid hardcoded `localhost:8080` image URLs during SSR and
  normalize leading slashes in the custom image loader
  ([#3582](https://github.com/open-telemetry/opentelemetry-demo/pull/3582))
* [cleanup] Remove product-reviews service
  ([#3587](https://github.com/open-telemetry/opentelemetry-demo/pull/3587))
* [cleanup] Remove LLM service
  ([#3599](https://github.com/open-telemetry/opentelemetry-demo/pull/3599))
* [cleanup] Remove tracetest
([#3602](https://github.com/open-telemetry/opentelemetry-demo/pull/3602),
  [#3603](https://github.com/open-telemetry/opentelemetry-demo/pull/3603))
* [accounting] Run the Kafka consumer as a hosted background service so process
  shutdown can stop the consumer cleanly
  ([#3608](https://github.com/open-telemetry/opentelemetry-demo/pull/3608))
* [chore] Add tests to agentic services
  ([#3611](https://github.com/open-telemetry/opentelemetry-demo/pull/3611))
* [payment] Annotate synthetic load-generator payment requests with the
  `user_agent.synthetic.type` semantic convention attribute.
  ([#3613](https://github.com/open-telemetry/opentelemetry-demo/pull/3613))
* [grafana] Add exemplar-to-logs navigation: metric exemplars now link to the
  Demo Dashboard's Log Records panel, filtered to the exemplar's trace ID. The
  `Service` filter is now multi-select with an "All" option so the trace's
  logs across every service involved are shown by default, with the option to
  narrow back down to a single service.
  ([#3617](https://github.com/open-telemetry/opentelemetry-demo/pull/3617))
* [checkout] Migrate OTLP exporters (traces, metrics, logs) from gRPC to
  http/protobuf
  ([#3618](https://github.com/open-telemetry/opentelemetry-demo/pull/3618))
* [shipping] Migrate OTLP exporters (traces, metrics, logs) from gRPC to
  http/protobuf
  ([#3619](https://github.com/open-telemetry/opentelemetry-demo/pull/3619))
* [grafana] Add a "Self-Observability" dashboard that visualizes the internal
  metrics emitted by the OpenTelemetry SDKs themselves (experimental
  `otel.sdk.*` semantic conventions), and opt the `ad`, `fraud-detection` and
  `kafka` (Java) services in to SDK self-monitoring via
  `OTEL_EXPERIMENTAL_SDK_TELEMETRY_VERSION=latest`.
  The dashboard is driven by a `Service` template variable, so any additional
  service that opts in appears automatically.
  ([#3620](https://github.com/open-telemetry/opentelemetry-demo/pull/3620),
  [#3653](https://github.com/open-telemetry/opentelemetry-demo/pull/3653))
* [cart] Make the `cartFailure` feature flag rate configurable as percentage
  (off - no failures, 10%, 25%, 50%, 75%, 90%, 100% - always fail) instead of
  a fixed all-or-nothing toggle, matching the `paymentFailure` pattern
  ([#3625](https://github.com/open-telemetry/opentelemetry-demo/pull/3625))
* [collector] Add `gen_ai_normalizer` processor to the traces pipeline to
  convert OpenLLMetry/Traceloop instrumentation telemetry (from the agent
  service) into official GenAI semantic conventions (`gen_ai.*` attributes).
  Bump collector-contrib to v0.155.0 which includes the processor
  ([#3604](https://github.com/open-telemetry/opentelemetry-demo/pull/3604))
* [load-generator] Fix `synthetic_request` (and `session.id`) baggage being
  discarded before reaching any backend service, due to the baggage-bearing
  context being attached inside a span's `with` block so that the span's exit
  detached past it. Regression introduced in #2265
  ([#3627](https://github.com/open-telemetry/opentelemetry-demo/pull/3627))
* [checkout] Annotate synthetic load-generator orders with the
  `user_agent.synthetic.type` semantic convention attribute on the `PlaceOrder`
  span.
  ([#3628](https://github.com/open-telemetry/opentelemetry-demo/pull/3628))
* [load-generator] Lower the `WebsiteBrowserUser` weight so only a small
  proportion of virtual users spawn a persistent headless Chromium process
  when browser traffic is enabled, instead of scaling 1:1 with `LOCUST_USERS`
  and exhausting the container's memory limit. Ratio is configurable via the
  new `LOCUST_HTTP_USER_WEIGHT` and `LOCUST_BROWSER_USER_WEIGHT` variables,
  documented in the load generator's README
  ([#3632](https://github.com/open-telemetry/opentelemetry-demo/pull/3632))
* [email] Set `event_name` on the order-confirmation log record
  (`email.confirmation_sent`), using the OTel Ruby Logs API's `event_name`
  parameter directly.
  ([#3633](https://github.com/open-telemetry/opentelemetry-demo/pull/3633))
* [profiles] Add resource attributes to profiles
  ([#3659](https://github.com/open-telemetry/opentelemetry-demo/pull/3659))
* [flagd] Fix OTel exporter config
  ([#3667](https://github.com/open-telemetry/opentelemetry-demo/pull/3667))
* [jaeger] Enable OTel semantics in Jaeger UI
  ([#3694](https://github.com/open-telemetry/opentelemetry-demo/pull/3694))

## 2.2.0

* [feat] add ipv6 support
  ([#2594](https://github.com/open-telemetry/opentelemetry-demo/pull/2594))
* [chore] Use pre-built nginx otel image
  ([#2614](https://github.com/open-telemetry/opentelemetry-demo/pull/2614))
* [grafana] Update grafana version to 12.2.0
  ([#2615](https://github.com/open-telemetry/opentelemetry-demo/pull/2615))
* [frontend] Fix navigation and cart math
  ([#2660](https://github.com/open-telemetry/opentelemetry-demo/pull/2660))
* [feat] Add Product Review service with AI-generated summaries
  ([#2663](https://github.com/open-telemetry/opentelemetry-demo/pull/2663))
* [chore] Upgrade OpenFeature and add fix deprecation warnings for dependency
  injection
  ([#2644](https://github.com/open-telemetry/opentelemetry-demo/pull/2644))
* [frontend] fix item calculation and shipping
  ([#2684](https://github.com/open-telemetry/opentelemetry-demo/pull/2684))
* [flagd-ui] add back legacy REST APIs to empower programmatic usage
  ([#2720](https://github.com/open-telemetry/opentelemetry-demo/pull/2720))
* [collector] Remove batch processor
  ([#2734](https://github.com/open-telemetry/opentelemetry-demo/pull/2734))
* [email] Add OTLP metrics and logs
  ([#2737](https://github.com/open-telemetry/opentelemetry-demo/pull/2737))
* [collector] [dockerstats/receiver] Set API version to 1.44
  ([#2767](https://github.com/open-telemetry/opentelemetry-demo/pull/2767))
* [cart] Add health check endpoint
  ([#2830](https://github.com/open-telemetry/opentelemetry-demo/pull/2830))
* [product-catalog] Use Postgres database for products
  ([#2859](https://github.com/open-telemetry/opentelemetry-demo/pull/2859))

## 2.1.3

* [chore] Fix postgresql container
  ([#2597](https://github.com/open-telemetry/opentelemetry-demo/pull/2597))

## 2.1.2

* [chore] add postgresql and opensearch containers to build workflow
  ([#2595](https://github.com/open-telemetry/opentelemetry-demo/pull/2595))

## 2.1.1

* Align env vars
  ([#2582](https://github.com/open-telemetry/opentelemetry-demo/pull/2582))
* [opensearch] Reduce OpenSearch container memory footprint
  ([#2587](https://github.com/open-telemetry/opentelemetry-demo/pull/2587))

## 2.1.0

* [chore] add GOMEMLIMIT to all Go services
  ([#2148](https://github.com/open-telemetry/opentelemetry-demo/pull/2148))
* [product-catalog] Simplify span event name
  ([#2150](https://github.com/open-telemetry/opentelemetry-demo/pull/2150))
* [cart] Refactor OpenFeature integration and add Dependency Injection support
  ([#2160](https://github.com/open-telemetry/opentelemetry-demo/pull/2160))
* [checkout]: change image from alpine to distroless to reduce size
  ([#2161](https://github.com/open-telemetry/opentelemetry-demo/pull/2161))
* [product-catalog]: change image from alpine to distroless to reduce size
  ([#2161](https://github.com/open-telemetry/opentelemetry-demo/pull/2161))
* [grafana] configure `traceToLogs` integration
  ([#2162](https://github.com/open-telemetry/opentelemetry-demo/pull/2162))
* [recommendation] change image from bookworm to alpine to reduce size
  ([#2164](https://github.com/open-telemetry/opentelemetry-demo/pull/2164))
* [fraud-detection] update distroless to debian12
  ([#2170](https://github.com/open-telemetry/opentelemetry-demo/pull/2170))
* [chore] bump dependent images
  ([#2179](https://github.com/open-telemetry/opentelemetry-demo/pull/2179))
* [image-provider]: replace bookworm image with nonroot alpine image
  ([#2193](https://github.com/open-telemetry/opentelemetry-demo/pull/2193))
* [kafka] update image to latest
  ([#2194](https://github.com/open-telemetry/opentelemetry-demo/pull/2194))
* [email] bump ruby and dependencies to latest and switch to alpine
  ([#2196](https://github.com/open-telemetry/opentelemetry-demo/pull/2196))
* [cart] Upgrade OpenFeature version and change Hooks integration
  ([#2199](https://github.com/open-telemetry/opentelemetry-demo/pull/2199))
* [shipping] refactor service to use actix-web and demo instrumentation library
  ([#2214](https://github.com/open-telemetry/opentelemetry-demo/pull/2214))
* [quote] replace debian image with latest alpine image
  ([#2216](https://github.com/open-telemetry/opentelemetry-demo/pull/2216))
* [payment] change image from alpine to distroless to reduce size
  ([#2224](https://github.com/open-telemetry/opentelemetry-demo/pull/2224))
* [frontend] change image from alpine to distroless to reduce size
  ([#2224](https://github.com/open-telemetry/opentelemetry-demo/pull/2224))
* [flagd-ui] change image from alpine to distroless to reduce size
  ([#2224](https://github.com/open-telemetry/opentelemetry-demo/pull/2224))
* [load-generator] Update locustfile for logging with TraceContext
  ([#2265](https://github.com/open-telemetry/opentelemetry-demo/pull/2265))
* [product-catalog] Add OTel grpc Logs to Product Catalog
  ([#2285](https://github.com/open-telemetry/opentelemetry-demo/pull/2285))
* [currency] update alpine to 3.21
  ([#2291](https://github.com/open-telemetry/opentelemetry-demo/pull/2291))
* [shipping]: replace debian image with distroless image
  ([#2294](https://github.com/open-telemetry/opentelemetry-demo/pull/2294))
* [currency] update alpine to 3.21
  ([#2291](https://github.com/open-telemetry/opentelemetry-demo/pull/2291))
* [currency] Update code to use new semconv and remove unused file
  ([#2319](https://github.com/open-telemetry/opentelemetry-demo/pull/2319))
* [load-generator] Split trace grouping based on workflow context
  ([#2321](https://github.com/open-telemetry/opentelemetry-demo/pull/2321))
* [image-provider] Add nginx metrics receiver and dashboard
  ([#2330](https://github.com/open-telemetry/opentelemetry-demo/pull/2330))
* [react-native-app] Update how resource attributes are set up
  ([#2331](https://github.com/open-telemetry/opentelemetry-demo/pull/2331))
* [cart] Upgrade OpenFeature and add new telemetry Hooks
  ([#2332](https://github.com/open-telemetry/opentelemetry-demo/pull/2332))
* [otel-collector] Add support for OpenSearch dynamic index
  ([#2363](https://github.com/open-telemetry/opentelemetry-demo/pull/2363))
* [checkout] Add OTel grpc Logs to checkout
  ([#2336](https://github.com/open-telemetry/opentelemetry-demo/pull/2336))
* [prometheus] Activate `keep_identifying_resource_attributes` and promote
  Kubernetes resource attributes as metric labels
  ([#2340](https://github.com/open-telemetry/opentelemetry-demo/pull/2340))
* [grafana] Add APM dashboard including service metrics, traces, and logs
  ([#2340](https://github.com/open-telemetry/opentelemetry-demo/pull/2340))
* [payment] Send logs to otel-collector via pino-opentelemetry-transport
  ([#2352]((https://github.com/open-telemetry/opentelemetry-demo/pull/2352)))
* [image-provider] Update to latest version of nginx and alpine
  ([#2369](https://github.com/open-telemetry/opentelemetry-demo/pull/2369))
* [chore] Upgrade Jaeger to v2
  ([#2389](https://github.com/open-telemetry/opentelemetry-demo/pull/2389))
* [load-generator] Fix Playwright wait until load state error
  ([#2374](https://github.com/open-telemetry/opentelemetry-demo/pull/2374))
* [flagd] Bump Flagd to v0.12.8 and get compliant `http.Server.request.duration`
  OTel metrics that can be used in the APM dashboard
  ([#2392](https://github.com/open-telemetry/opentelemetry-demo/pull/2392))
* [prometheus / grafana] Add Linux monitoring dashboard
  ([#2395](https://github.com/open-telemetry/opentelemetry-demo/pull/2395))
* [prometheus /grafana] Add alerting demo through the `CartAddItemHighLatency`
  alert rule
  ([#2401](https://github.com/open-telemetry/opentelemetry-demo/pull/2401))
* [cart] Enable automatic generation of `service.instance.id`
  ([#2402](https://github.com/open-telemetry/opentelemetry-demo/pull/2402))
* [grafana] Update OpenSearch logs index in APM Dashboards
  ([#2419](https://github.com/open-telemetry/opentelemetry-demo/pull/2419))
* [flagd-ui] Rewrite Flagd UI in Elixir
  ([#2427](https://github.com/open-telemetry/opentelemetry-demo/pull/2427))
* [frontend-proxy] Add redirects for web UI paths to ensure proper asset loading
  ([#2476](https://github.com/open-telemetry/opentelemetry-demo/pull/2476))
* [chore] Bump dependent images
  ([#2477](https://github.com/open-telemetry/opentelemetry-demo/pull/2477))
* [email] Add memory leak scenario to email service
  ([#2481](https://github.com/open-telemetry/opentelemetry-demo/pull/2481))
* [checkout] Add graceful shutdown to checkout service
  ([#2491](https://github.com/open-telemetry/opentelemetry-demo/pull/2491))
* [shipping] Use cumulative metrics in shipping service to be consistent
  with the other services of the demo
  ([#2503](https://github.com/open-telemetry/opentelemetry-demo/pull/2503))
* [grafana] APM dashboard: Add host metrics per service instance
  ([#2507](https://github.com/open-telemetry/opentelemetry-demo/pull/2507))
* [react-native-app] Make frontend proxy URL configurable through app settings
  ([#2531](https://github.com/open-telemetry/opentelemetry-demo/pull/2531))

## 2.0.2

* [frontend] Update OpenTelemetry Browser SDK initialization
  ([#2092](https://github.com/open-telemetry/opentelemetry-demo/pull/2092))
* [quote] Updated open-telemetry/exporter-otlp to 1.2.1 which includes the
  fix for `IS_REMOTE` flag feature
  ([#2112](https://github.com/open-telemetry/opentelemetry-demo/pull/2112))
* [load-generator] Change OpenFeature Evaluation to Remote Evaluation Protocol,
  based on [this issue in OpenFeature/python-sdk-contrib](https://github.com/open-feature/python-sdk-contrib/issues/198)
  ([#2114](https://github.com/open-telemetry/opentelemetry-demo/pull/2114))
* [flagd-ui] increase memory to 100MB
  ([#2120](https://github.com/open-telemetry/opentelemetry-demo/pull/2120))
* [cartservice] change custom metrics to use seconds
  ([#2135](https://github.com/open-telemetry/opentelemetry-demo/pull/2135))
* [otel-collector] Fix OTel Collector meta-monitoring, export metrics using
  the HTTP port
  ([#2502](https://github.com/open-telemetry/opentelemetry-demo/pull/2502))

## 2.0.1

* [chore] Use Linkspector to check links
  ([#2070](https://github.com/open-telemetry/opentelemetry-demo/pull/2070))
* [frontend] Cypress tests base image updated to 14.0.3
  ([#2072](https://github.com/open-telemetry/opentelemetry-demo/pull/2072))
* [grafana] Update dashboards with service map
  ([#2085](https://github.com/open-telemetry/opentelemetry-demo/pull/2085))

## 2.0.0

* [grafana] Update grafana to 11.3.0
  ([#1764](https://github.com/open-telemetry/opentelemetry-demo/pull/1764))
* [chore] Move build args to .env file
  ([#1767](https://github.com/open-telemetry/opentelemetry-demo/pull/1767))
* [frontendproxy] add access logs
  ([#1768](https://github.com/open-telemetry/opentelemetry-demo/pull/1768))
* [grafana] Fix Dashboards
  ([#1779](https://github.com/open-telemetry/opentelemetry-demo/pull/1779))
* [accountingservice] bump OpenTelemetry .NET Automatic Instrumentation
  to 1.9.0 ([#1780](https://github.com/open-telemetry/opentelemetry-demo/pull/1780))
* [react-native-app] Add React Native example app
  ([#1781](https://github.com/open-telemetry/opentelemetry-demo/pull/1781))
* [chore] Add multi-platform build support
  ([#1785](https://github.com/open-telemetry/opentelemetry-demo/pull/1785))
* [chore] update memory limits for flagd, flagdui, and loadgenerator
  ([#1786](https://github.com/open-telemetry/opentelemetry-demo/pull/1786))
* [chore] Generate protobuf code for Go and Python services
  ([#1794](https://github.com/open-telemetry/opentelemetry-demo/pull/1784))
* [paymentservice] Add nodejs instrumentation for runtime metrics
  ([#1797](https://github.com/open-telemetry/opentelemetry-demo/pull/1797))
* [flagd and paymentservice] Update `paymentServiceFailure` to use a list of
  variants and add loyalty level attributes to spans. Added `service.name` to logs.
  ([#1815](https://github.com/open-telemetry/opentelemetry-demo/pull/1815))
* [accounting] rename accountingservice to accounting
  ([#1827](https://github.com/open-telemetry/opentelemetry-demo/pull/1827))
* [cartservice] - Add Exemplars to Cart Service
  ([#1830](https://github.com/open-telemetry/opentelemetry-demo/pull/1830))
* [ad] rename adservice to ad
  ([#1832](https://github.com/open-telemetry/opentelemetry-demo/pull/1832))
* [grafana] Add Exemplars Dashboard
  ([#1836](https://github.com/open-telemetry/opentelemetry-demo/pull/1836))
* [quote] rename quoteservice to quote
  ([#1838](https://github.com/open-telemetry/opentelemetry-demo/pull/1838))
* [cart] rename cartservice to cart
  ([#1839](https://github.com/open-telemetry/opentelemetry-demo/pull/1839))
* [flagd-ui] rename flagdui to flagd-ui
  ([#1840](https://github.com/open-telemetry/opentelemetry-demo/pull/1840))
* [otel-collector] rename otelcol to otel-collector
  ([#1841](https://github.com/open-telemetry/opentelemetry-demo/pull/1841))
* [shipping] rename shippingservice to shipping
  ([#1842](https://github.com/open-telemetry/opentelemetry-demo/pull/1842))
* [chore] Update demo Dependencies (Collector, Grafana, FlagD, Jaeger, Prometheus)
  ([#1855](https://github.com/open-telemetry/opentelemetry-demo/pull/1855))
* [load-generator] rename loadgenerator to load-generator
  ([#1856](https://github.com/open-telemetry/opentelemetry-demo/pull/1856))
* [image-provider] rename imageprovider to image-provider
  ([#1857](https://github.com/open-telemetry/opentelemetry-demo/pull/1857))
* [currency] rename currencyservice to currency
  ([#1858](https://github.com/open-telemetry/opentelemetry-demo/pull/1858))
* [email] rename emailservice to email
  ([#1861](https://github.com/open-telemetry/opentelemetry-demo/pull/1861))
* [fraud-detection] rename frauddetectionservice to fraud-detection
  ([#1862](https://github.com/open-telemetry/opentelemetry-demo/pull/1862))
* [payment] rename paymentservice to payment
  ([#1863](https://github.com/open-telemetry/opentelemetry-demo/pull/1863))
* [recommendation] rename recommendationservice to recommendation
  ([#1865](https://github.com/open-telemetry/opentelemetry-demo/pull/1865))
* [product-catalog] rename productcatalogservice to product-catalog
  ([#1864](https://github.com/open-telemetry/opentelemetry-demo/pull/1864))
* [checkout] rename checkoutservice to checkout
  ([#1867](https://github.com/open-telemetry/opentelemetry-demo/pull/1867))
* [chore] remove `SERVICE_` from environment variables
  ([#1897](https://github.com/open-telemetry/opentelemetry-demo/pull/1897))
* [frontend-proxy] rename frontendproxy to frontend-proxy
  ([#1910](https://github.com/open-telemetry/opentelemetry-demo/pull/1910))
* [product-catalog] load product list on a periodic timer
  ([#1919](https://github.com/open-telemetry/opentelemetry-demo/pull/1919))
* [flagd-ui] fixed eslint ignore comment with useCallback
  ([#1923](https://github.com/open-telemetry/opentelemetry-demo/pull/1923))
* [frontend-proxy] fix envoy access logs
  ([#1930](https://github.com/open-telemetry/opentelemetry-demo/pull/1930))
* [chore] Add memory for frontend-proxy, kafka, grafana, opensearch
  ([#1931](https://github.com/open-telemetry/opentelemetry-demo/pull/1931))
* [frontendproxy] fix Docker compose DNS resolver with envoy 1.32
  ([#1936](https://github.com/open-telemetry/opentelemetry-demo/pull/1936))
* [chore] Generate protobuf code for Typescript service - Frontend
  ([#1954](https://github.com/open-telemetry/opentelemetry-demo/pull/1954))
* [accounting] bump OpenTelemetry .NET Automatic Instrumentation to 1.10.0
  ([#1998](https://github.com/open-telemetry/opentelemetry-demo/pull/1998))
* [frontend] update to Node 22
  ([#2025](https://github.com/open-telemetry/opentelemetry-demo/pull/2025))
* [frontend] move page titles to individual pages
  ([#2025](https://github.com/open-telemetry/opentelemetry-demo/pull/2025))

## 1.12.0

* [accountingservice] allow running the container with non root user
  ([#1692](https://github.com/open-telemetry/opentelemetry-demo/pull/1692))
* [chore] Add yamllint to `make all`
  ([#1707](https://github.com/open-telemetry/opentelemetry-demo/pull/1707))
* [chore] Fix gen-proto for accountingservice
  ([#1709](https://github.com/open-telemetry/opentelemetry-demo/pull/1709))
* [chore] Add depends on to otelcol to wait on healthy opensearch
  ([#1724](https://github.com/open-telemetry/opentelemetry-demo/pull/1724))
* [flagd-ui] Add UI for managing Flagd feature flags
  ([#1725](https://github.com/open-telemetry/opentelemetry-demo/pull/1725))
* [accountingservice] bump OpenTelemetry .NET Automatic Instrumentation
  to 1.8.0 together with other dependencies
  ([#1727](https://github.com/open-telemetry/opentelemetry-demo/pull/1727))
* [frontend] fix imageSlowLoad headers not applied
  to 1.8.0 together with other dependencies
  ([#1733](https://github.com/open-telemetry/opentelemetry-demo/pull/1733))
* [cartservice] Propagate cartservice exceptions
  ([#1744](https://github.com/open-telemetry/opentelemetry-demo/pull/1744))
* [cartservice] Update cart service to fail when cartServiceFailure is enabled
  ([#1748](https://github.com/open-telemetry/opentelemetry-demo/pull/1748))

## 1.11.1

* [otel-col] Add docker stats receiver
  ([#1650](https://github.com/open-telemetry/opentelemetry-demo/pull/1650))
* [otel-col] strip high-cardinality segments of span names
  ([#1668](https://github.com/open-telemetry/opentelemetry-demo/pull/1668))
* [tests] run trace based tests concurrently
  ([#1659](https://github.com/open-telemetry/opentelemetry-demo/pull/1659))
* [otel-col] Set OTLP receiver endpoint to avoid breaking changes
  ([#1662](https://github.com/open-telemetry/opentelemetry-demo/pull/1662))
* [accountingservice] increase memory to 120MB
  ([#1666](https://github.com/open-telemetry/opentelemetry-demo/pull/1666))
* [frontend] Update nodejs to latest LTS and bump dependencies
  ([#1670](https://github.com/open-telemetry/opentelemetry-demo/pull/1670))
* [otel-col] Add host metrics receiver
  ([#1675](https://github.com/open-telemetry/opentelemetry-demo/pull/1675))
* [adservice] bump dependencies & gradle version
  ([#1681](https://github.com/open-telemetry/opentelemetry-demo/pull/1681))

## 1.11.0

* [accountingservice] convert from Go service to .NET service, uses
  OpenTelemetry .NET Automatic Instrumentation.
  ([#1538](https://github.com/open-telemetry/opentelemetry-demo/pull/1538))
* [frontend] fixed default flagd port for HTTPS connections
  ([#1609](https://github.com/open-telemetry/opentelemetry-demo/pull/1609))
* [cartservice] bump .NET package to 1.9.0 release
  ([#1610](https://github.com/open-telemetry/opentelemetry-demo/pull/1610))
* [Valkey] Replace Redis with Valkey
  ([#1619](https://github.com/open-telemetry/opentelemetry-demo/pull/1619))
* [recommendation] updated flag name to match flagd configuration
  ([#1634](https://github.com/open-telemetry/opentelemetry-demo/pull/1634))

## 1.10.0

* [frauddetectionservice] use span links when consuming from Kafka
  ([#1501](https://github.com/open-telemetry/opentelemetry-demo/pull/1501))
* [frontend] reunite trace from loadgenerator
  ([#1506](https://github.com/open-telemetry/opentelemetry-demo/pull/1506))
* [repo] add traceBasedTests image to published images
  ([#1507](https://github.com/open-telemetry/opentelemetry-demo/pull/1507))
* [quoteservice] add manual metric, export logs periodically
  ([#1519](https://github.com/open-telemetry/opentelemetry-demo/pull/1519))
* [flagd] export flagd traces to otel collector
  ([#1522](https://github.com/open-telemetry/opentelemetry-demo/pull/1522))
* [frontend] Pass down image optimization requests to imageprovider
  ([#1522](https://github.com/open-telemetry/opentelemetry-demo/pull/1522))
* [kafka] add kafkaQueueProblems feature flag
  ([#1528](https://github.com/open-telemetry/opentelemetry-demo/pull/1528))
* [otelcollector] Add `redisreceiver`
  ([#1537](https://github.com/open-telemetry/opentelemetry-demo/pull/1537))
* [traceBasedTests] update to v1.0.0
  ([#1551](https://github.com/open-telemetry/opentelemetry-demo/pull/1551))
* [flagd] update to 0.10.1 and set 50M memory limit
  ([#1554](https://github.com/open-telemetry/opentelemetry-demo/pull/1554))
* [loadgenerator] Configure feature flag evaluation tracing
  ([#1553](https://github.com/open-telemetry/opentelemetry-demo/pull/1553))
* [recommendationservice] Configure feature flag evaluation tracing
  ([#1553](https://github.com/open-telemetry/opentelemetry-demo/pull/1553))
* [loadgenerator] Fix feature flag hooks setter method
  ([#1556](https://github.com/open-telemetry/opentelemetry-demo/pull/1556))
* [frontend] Slowloading of images based on imageSlowLoad flag
  ([#1515](https://github.com/open-telemetry/opentelemetry-demo/pull/1486))
* [frontend] Fix imageloading issues on optimized images. bump next.js version
  ([#1571](https://github.com/open-telemetry/opentelemetry-demo/pull/1571))
* [cartservice] bump .NET package to 1.8.1 release
  ([#1514](https://github.com/open-telemetry/opentelemetry-demo/pull/1514),
   [#1580](https://github.com/open-telemetry/opentelemetry-demo/pull/1580))
* [kafka] Fix permission issue with the telemetry agent when running in docker compose
  ([#1574](https://github.com/open-telemetry/opentelemetry-demo/pull/1574))
* [flagd] Add flagd service to minimal docker compose deployment
  ([#1585](https://github.com/open-telemetry/opentelemetry-demo/pull/1585))
* [kafka] Increase memory and Java heap limits
  ([#1592](https://github.com/open-telemetry/opentelemetry-demo/pull/1592))
* chore: Add service version to OTEL_RESOURCE_ATTRIBUTES
  ([#1594](https://github.com/open-telemetry/opentelemetry-demo/pull/1594))
* [checkout] increase Kafka resiliency and observability
  ([#1590](https://github.com/open-telemetry/opentelemetry-demo/pull/1590))

## 1.9.0

* [chore] docker compose: add container name as tag attribute to container logs
* [featureflag] deprecate in favor of flagd
  ([#1338](https://github.com/open-telemetry/opentelemetry-demo/pull/1388))
* [checkoutservice] add producer interceptor for tracing
  ([#1400](https://github.com/open-telemetry/opentelemetry-demo/pull/1400))
* [chore] increase memory for Collector and Jaeger
  ([#1396](https://github.com/open-telemetry/opentelemetry-demo/pull/1396))
* [chore] fix Make targets for restart and redeploy
  ([#1397](https://github.com/open-telemetry/opentelemetry-demo/pull/1397))
* [chore] add nightly releases
  ([#1398](https://github.com/open-telemetry/opentelemetry-demo/pull/1398))
* [checkoutservice] add producer interceptor for tracing
  ([#1400](https://github.com/open-telemetry/opentelemetry-demo/pull/1400))
* [productcatalogservice] fix graceful shutdown issues
  ([#1402](https://github.com/open-telemetry/opentelemetry-demo/pull/1402))
* [chore] remove unused integration test
  ([#1406](https://github.com/open-telemetry/opentelemetry-demo/pull/1406))
* [CartService] - Add Host Detector
  ([#1415](https://github.com/open-telemetry/opentelemetry-demo/pull/1415))
* [chore] - add tests and odd profiles to make stop
  ([#1427](https://github.com/open-telemetry/opentelemetry-demo/pull/1427))
* [shippingservice] fix context propagation
  ([#1433](https://github.com/open-telemetry/opentelemetry-demo/pull/1433))
* [chore] - Update Telemetry Components
  ([#1440](https://github.com/open-telemetry/opentelemetry-demo/pull/1440))
* [loadgenerator] emit logs via OTLP
  ([#1446](https://github.com/open-telemetry/opentelemetry-demo/pull/1446))
* [frontend] reset quantity when new product selected
  ([#1447](https://github.com/open-telemetry/opentelemetry-demo/pull/1447))
* [paymentservice] add paymentServiceFailure feature flag
  ([#1449](https://github.com/open-telemetry/opentelemetry-demo/pull/1449))
* [checkoutservice] add paymentServiceUnreachable feature flag
  ([#1449](https://github.com/open-telemetry/opentelemetry-demo/pull/1449))
* [Frontend-proxy] Add restart policy to compose file
  ([#1448](https://github.com/open-telemetry/opentelemetry-demo/pull/1448))
* [cartservice] update .NET to .NET 8.0.3
  ([#1460](https://github.com/open-telemetry/opentelemetry-demo/pull/1460))
* [adservice] add adServiceManualGC feature flag
  ([#1463](https://github.com/open-telemetry/opentelemetry-demo/pull/1463))
* [frontendproxy] remove deprecated start_child_span option
  ([#1469](https://github.com/open-telemetry/opentelemetry-demo/pull/1469))
* [currency] fix metric name
  ([#1470](https://github.com/open-telemetry/opentelemetry-demo/pull/1470))
* [frontend] disable instrumentation-fs library
  ([#1473](https://github.com/open-telemetry/opentelemetry-demo/pull/1473))
* [Imageprovider] Create Nginx service to host images, add instrumentation to it
  ([#1462](https://github.com/open-telemetry/opentelemetry-demo/pull/1462))
* [loadgenerator] added loadgeneratorFloodHomepage flagd
  ([#1486](https://github.com/open-telemetry/opentelemetry-demo/pull/1486))
* [adservice] add adServiceHighCpu feature flag
  ([#1510](https://github.com/open-telemetry/opentelemetry-demo/pull/1510))

## 1.8.0

* [grafana] update grafana to 10.2.3
  ([#1332](https://github.com/open-telemetry/opentelemetry-demo/pull/1332))
* [frontendproxy] Enable envoy environment resource detector
  ([#1291](https://github.com/open-telemetry/opentelemetry-demo/pull/1291))
* [currencyservice] - add package name prefix to `rpc.service` attribute
  ([#1333](https://github.com/open-telemetry/opentelemetry-demo/pull/1333))
* [currency] fix metric exporter options
  ([#1335](https://github.com/open-telemetry/opentelemetry-demo/pull/1335))
* [ffspostgres] define and use demo specific postgres image
  ([#1338](https://github.com/open-telemetry/opentelemetry-demo/pull/1338))
* [loadgenerator, frontend] enable browser traffic in loadgenerator using playwright
  ([#1345](https://github.com/open-telemetry/opentelemetry-demo/pull/1345))
* [accountingservice] update wiki link
  ([#1346](https://github.com/open-telemetry/opentelemetry-demo/pull/1346))
* [checkoutservice] update wiki link
  ([#1346](https://github.com/open-telemetry/opentelemetry-demo/pull/1346))
* [productcatalogservice] update wiki link
  ([#1346](https://github.com/open-telemetry/opentelemetry-demo/pull/1346))
* [adservice] added group and anonymous read permission to
  opentelemetry-javaagent.jar
  ([#1348](https://github.com/open-telemetry/opentelemetry-demo/pull/1348))
* [frauddetectionservice] added group and anonymous read permission to
  opentelemetry-javaagent.jar
  ([#1348](https://github.com/open-telemetry/opentelemetry-demo/pull/1348))
* [adservice] Major version update for Java instrumentation, version 2.0.0
  ([#1352](https://github.com/open-telemetry/opentelemetry-demo/pull/1352))
* [frauddetectionservice] Major version update for Java instrumentation,
  version 2.0.0
  ([#1352](https://github.com/open-telemetry/opentelemetry-demo/pull/1352))
* [kafka] Major version update for Java instrumentation, version 2.0.0
  ([#1352](https://github.com/open-telemetry/opentelemetry-demo/pull/1352))
* Align env variables for OTLP ports
  ([#1353](https://github.com/open-telemetry/opentelemetry-demo/pull/1353))
* Update dependent services - Collector, Grafana, Jaeger, Prometheus, etc.
  ([#1354](https://github.com/open-telemetry/opentelemetry-demo/pull/1354))
* [OpenSearch] Use native OpenSearch exporter from Collector
  ([#1356](https://github.com/open-telemetry/opentelemetry-demo/pull/1356))
* Update GO SDKs & fix metrics config
  ([#1357](https://github.com/open-telemetry/opentelemetry-demo/pull/1357))
* Update Python SDKs
  ([#1358](https://github.com/open-telemetry/opentelemetry-demo/pull/1358))
* [loadgenerator] fix browser traffic enabled flag
  ([#1359](https://github.com/open-telemetry/opentelemetry-demo/pull/1359))
* [productcatalog] allow products to be extended
  ([#1363](https://github.com/open-telemetry/opentelemetry-demo/pull/1363))
* [tests] update trace based tests for semantic conventions
  ([#1377](https://github.com/open-telemetry/opentelemetry-demo/pull/1377))
* [currencyservice] Add OTLP logs
  ([#1378](https://github.com/open-telemetry/opentelemetry-demo/pull/1378))
* [cartservice] update .NET to .NET 8.0.2
  ([#1380](https://github.com/open-telemetry/opentelemetry-demo/pull/1380))

## 1.7.2

* [cartservice] update .NET package to 1.7.0 release
  ([#1326](https://github.com/open-telemetry/opentelemetry-demo/pull/1326))
* [loadgenerator and recommendationservice] Update python base image
  ([#1329](https://github.com/open-telemetry/opentelemetry-demo/pull/1329))

## 1.7.1

* [grafana] revert to 10.2.0
* [cartservice] disable config reload
  ([#1312](https://github.com/open-telemetry/opentelemetry-demo/pull/1312))
* [cartservice] fixed cartServiceFailure feature flag
  ([#1313](https://github.com/open-telemetry/opentelemetry-demo/pull/1313))
* [accountingservice] Update dependencies and semconv
* ([#1316](https://github.com/open-telemetry/opentelemetry-demo/pull/1316))
* [featureflagservice] Allow setting initial feature flag values
  ([#1319](https://github.com/open-telemetry/opentelemetry-demo/pull/1319))

## 1.7.0

* update PHP quoteservice to use 1.0.0
  ([#1236](https://github.com/open-telemetry/opentelemetry-demo/pull/1236))
* Add ability to do probabilistic A/B testing with feature flags
  ([#1237](https://github.com/open-telemetry/opentelemetry-demo/pull/1237))
* add env var for pinning trace-based test tool version
  ([#1239](https://github.com/open-telemetry/opentelemetry-demo/pull/1239))
* [cartservice] Add .NET memory, CPU, and thread metrics
  ([#1265](https://github.com/open-telemetry/opentelemetry-demo/pull/1265))
* [cartservice] update .NET to .NET 8.0
  ([#1272](https://github.com/open-telemetry/opentelemetry-demo/pull/1272))
* update loadgenerator dependencies and the base image
  ([#1274](https://github.com/open-telemetry/opentelemetry-demo/pull/1274))
* [currencyservice]: update opentelemetry-cpp to 1.12.0
  ([#1275](https://github.com/open-telemetry/opentelemetry-demo/pull/1275))
* [currencyservice] bring back multistage build
  ([#1276](https://github.com/open-telemetry/opentelemetry-demo/pull/1276))
* fix env var for pinning trace-based test tool version
  ([#1283](https://github.com/open-telemetry/opentelemetry-demo/pull/1283))
* [accountingservice] Add additional attributes to Kafka spans
  ([#1286](https://github.com/open-telemetry/opentelemetry-demo/pull/1286))
* [shippingservice] update Rust OTel libraries to 0.21
  ([#1287](https://github.com/open-telemetry/opentelemetry-demo/pull/1287))

## 1.6.0

* update PHP quoteservice to use RC1
  ([#1114](https://github.com/open-telemetry/opentelemetry-demo/pull/1114))
* [cartservice] update .NET package to 1.6.0 release
  ([#1115](https://github.com/open-telemetry/opentelemetry-demo/pull/1115))
* Set metric description to blank for rpc.server.duration and queueSize
  ([#1120](https://github.com/open-telemetry/opentelemetry-demo/pull/1120))
* slugify Grafana dashboard name
  ([#1121](https://github.com/open-telemetry/opentelemetry-demo/pull/1121))
* [kafka frauddetection adservice] update java agent versions
  ([#1132](https://github.com/open-telemetry/opentelemetry-demo/pull/1132))
* update dependent components to latest versions
  ([#1146](https://github.com/open-telemetry/opentelemetry-demo/pull/1146))
* [prometheus] Enabled support for the OTLP write receiver
  ([#1149](https://github.com/open-telemetry/opentelemetry-demo/pull/1149))
* [grafana] fix dashboard metric names and update settings
  ([#1150](https://github.com/open-telemetry/opentelemetry-demo/pull/1150))
* [otelcol] add httpcheck receiver for synthetic check of frontendproxy
  ([#1162](https://github.com/open-telemetry/opentelemetry-demo/pull/1162))
* pinning trace-based test tool version and adding files as volumes
  ([#1182](https://github.com/open-telemetry/opentelemetry-demo/pull/1182))
* [jaeger] fix Jager SPM / Monitor support
  ([#1174](https://github.com/open-telemetry/opentelemetry-demo/pull/1174))
* [otelcol] merge configuration files for base and observability configs
  ([#1173](https://github.com/open-telemetry/opentelemetry-demo/pull/1173))
* [frontendproxy] Fix service graph by enabling client spans in envoy proxy
  ([#1180](https://github.com/open-telemetry/opentelemetry-demo/pull/1180))
* [java-services] Update java, gradle and OTel agent versions
  ([#1183](https://github.com/open-telemetry/opentelemetry-demo/pull/1183))
* [opensearch] Add OpenSearch as an OTLP Logging backend
  ([#1151](https://github.com/open-telemetry/opentelemetry-demo/pull/1151))
* [opensearch] Add Grafana dashboard panels for OpenSearch log data
  ([#1193](https://github.com/open-telemetry/opentelemetry-demo/pull/1193))
* [go-sdk] Workaround: disable gRPC metrics in Go services
  ([#1205](https://github.com/open-telemetry/opentelemetry-demo/pull/1205))

## 1.5.0

* update trace-based tests to test stream events
  ([#1072](https://github.com/open-telemetry/opentelemetry-demo/pull/1072))
* Add cartServiceFailure feature flag triggering Cart Service errors
  ([#824](https://github.com/open-telemetry/opentelemetry-demo/pull/824))
* [paymentservice] update JS SDKs to 1.12.0/0.38.0
  ([#853](https://github.com/open-telemetry/opentelemetry-demo/pull/853))
* [frontend] update JS SDKs to 1.12.0/0.38.0
  ([#853](https://github.com/open-telemetry/opentelemetry-demo/pull/853))
* [chore] use `otel-demo` namespace for generated kubernetes manifests
  ([#848](https://github.com/open-telemetry/opentelemetry-demo/pull/848))
* [collector] update collector version to 0.76.1 and remove connectors feature gate.
  ([#857](https://github.com/open-telemetry/opentelemetry-demo/pull/857))
* [shippingservice] update rust version and dependencies
  ([#865](https://github.com/open-telemetry/opentelemetry-demo/pull/865))
* [load generator] Bump loagen dependencies
  ([#869](https://github.com/open-telemetry/opentelemetry-demo/pull/869))
* [grafana] fix demo dashboard to be compatible with spanmetrics connector
  ([#874](https://github.com/open-telemetry/opentelemetry-demo/pull/874))
* [quoteservice] enabling batch span processor metrics
  ([#878](https://github.com/open-telemetry/opentelemetry-demo/pull/878))
* [kafka] remove KRaft mode support workarounds
  ([#880](https://github.com/open-telemetry/opentelemetry-demo/pull/880))
* [currencyservice] Fix OTel C++ build and update OTel version to 1.9.0
  ([#886](https://github.com/open-telemetry/opentelemetry-demo/pull/886))
* [featureflagservice] Upgrade opentelemetry_ecto to 1.1.1
  ([#899](https://github.com/open-telemetry/opentelemetry-demo/pull/899))
* [currencyservice] Fix OTLP export to use default env vars
  ([#904](https://github.com/open-telemetry/opentelemetry-demo/pull/904))
* [featureflagservice] Bump OTP version to 26.0
  ([#903](https://github.com/open-telemetry/opentelemetry-demo/pull/903))
* Regenerate kubernetes manifest and add auto-generate comment
  ([#909](https://github.com/open-telemetry/opentelemetry-demo/pull/909))
* [loadgenerator] fix redirect on recommendations load
  ([#913](https://github.com/open-telemetry/opentelemetry-demo/pull/913))
* [loadgenerator] run load through frontend proxy (Envoy)
  ([#914](https://github.com/open-telemetry/opentelemetry-demo/pull/914))
* [cartservice] update .NET package to 1.5.0 release
  ([#935](https://github.com/open-telemetry/opentelemetry-demo/pull/935))
* [cartservice] update service to .NET 7
  ([#942](https://github.com/open-telemetry/opentelemetry-demo/pull/942))
* [tests] Add trace-based testing examples
  ([#877](https://github.com/open-telemetry/opentelemetry-demo/pull/877))
* Introduce minimal mode to run demo
  ([#872](https://github.com/open-telemetry/opentelemetry-demo/pull/872))
* [frontendproxy]Envoy expose a route for the collector to route frontend spans
  ([#938](https://github.com/open-telemetry/opentelemetry-demo/pull/938))
* [frontend] update JS SDKs to 1.15.0/0.41.0
  ([#853](https://github.com/open-telemetry/opentelemetry-demo/pull/853))
* [shippingservice] Update Rust dependencies and add TelemetryResourceDetector
  ([#972](https://github.com/open-telemetry/opentelemetry-demo/pull/972))
* Update frontendproxy's env for minimal
  ([#983](https://github.com/open-telemetry/opentelemetry-demo/pull/983))
* [FeatureFlagService] Update dependencies
  ([#992](https://github.com/open-telemetry/opentelemetry-demo/pull/992))
* [currencyService] Update OTel dependency
  ([#991](https://github.com/open-telemetry/opentelemetry-demo/pull/991))
* [LoadGenerator & RecommendatationService] update dependencies
  ([#988](https://github.com/open-telemetry/opentelemetry-demo/pull/988))
* [FraudDetectionService] Updated Kotlin version and OTel dependencies
  ([#987](https://github.com/open-telemetry/opentelemetry-demo/pull/987))
* [quoteservice] update php dependencies
  ([#1009](https://github.com/open-telemetry/opentelemetry-demo/pull/1009))
* [tests] Update trace-based tests run script
  ([#1018](https://github.com/open-telemetry/opentelemetry-demo/pull/1018))
* [PaymentService] Update node to LTS version and bump deps
  ([#1029](https://github.com/open-telemetry/opentelemetry-demo/pull/1029))
* [frontend] Update dependencies
  ([#1054](https://github.com/open-telemetry/opentelemetry-demo/pull/1054))
* [frontendproxy] Fix typo URL endpoint for FrontendProxy
  ([#1075](https://github.com/open-telemetry/opentelemetry-demo/pull/1075))
* [checkoutservice] Upgrade Shopify/sarama to IBM/sarama
  ([#1083](https://github.com/open-telemetry/opentelemetry-demo/pull/1083))
* [accountingservice] Upgrade Shopify/sarama to IBM/sarama
  ([#1083](https://github.com/open-telemetry/opentelemetry-demo/pull/1083))
* Update Telemetry Components
  ([#1085](https://github.com/open-telemetry/opentelemetry-demo/pull/1085))
* [cartservice] Support for logs
  ([#1086](https://github.com/open-telemetry/opentelemetry-demo/pull/1086))
* [TraceTests] Update span attributes to align with new IBM/sarama instrumentation
  ([#1096](https://github.com/open-telemetry/opentelemetry-demo/pull/1096))

## 1.4.0

* [cart] use 60m TTL for cart entries in redis
  ([#779](https://github.com/open-telemetry/opentelemetry-demo/pull/779))
* spanmetrics dashboard service&operation rates & latencies
  ([#787](https://github.com/open-telemetry/opentelemetry-demo/pull/787))
* Adds Kubernetes manifests for the demo
  ([#791](https://github.com/open-telemetry/opentelemetry-demo/pull/791))
* [bug] fixing quoteservice metrics exporting (PHP)
  ([#793](https://github.com/open-telemetry/opentelemetry-demo/pull/793))
* Added app.session.id attribute to frontend spans
  ([#795](https://github.com/open-telemetry/opentelemetry-demo/pull/795))
* Add logs for Ad service and Recommendation service
  ([#796](https://github.com/open-telemetry/opentelemetry-demo/pull/796))
* Opentelemetry Collector Data Flow Dashboard
  ([#797](https://github.com/open-telemetry/opentelemetry-demo/pull/797))
* Fixed shipping update in the frontend UI when number of products in cart
  changes
  ([#799](https://github.com/open-telemetry/opentelemetry-demo/pull/799))
* Update frontend JavaScript SDKs to: 1.10.1/0.36.x
  ([#805](https://github.com/open-telemetry/opentelemetry-demo/pull/805))
* Fix http.status_code on error in frontend
  ([#810](https://github.com/open-telemetry/opentelemetry-demo/pull/810))
* Fix bug in shipping calculation
  ([#814](https://github.com/open-telemetry/opentelemetry-demo/pull/814))
* Reduce Kafka mem allocation
  ([#798](https://github.com/open-telemetry/opentelemetry-demo/pull/798))
* Updated frontend web tracer to us batch processor
  ([#819](https://github.com/open-telemetry/opentelemetry-demo/pull/819))
* Moved env platform flag to the footer, changed it to free text
  ([#818](https://github.com/open-telemetry/opentelemetry-demo/pull/818))
* Update OTel Collector
  ([#822](https://github.com/open-telemetry/opentelemetry-demo/pull/822))
* Update OTel Collector to use spanmetrics connector instead of spanmetrics
  processors
  ([#829](https://github.com/open-telemetry/opentelemetry-demo/pull/829))

## 1.3.1

* [docs] Drop docs folder as step in migration to OTel website
  ([#729](https://github.com/open-telemetry/opentelemetry-demo/issues/729))
* rename proto package from hipstershop to oteldemo
  ([#740](https://github.com/open-telemetry/opentelemetry-demo/pull/740))
* Removed unnecessary code from Program.cs
  ([#754](https://github.com/open-telemetry/opentelemetry-demo/pull/754))
* feature flag service: update the dependency tls_certificate_check and bump to
  OTP-25 ([#756](https://github.com/open-telemetry/opentelemetry-demo/pull/756))
* Bump up OTEL Java Agent version to 1.23.0
  ([#757](https://github.com/open-telemetry/opentelemetry-demo/pull/757))
* Add counter metric to currency service (C++)
  ([#759](https://github.com/open-telemetry/opentelemetry-demo/issues/759))
* Use browserDetector to populate browser info to frontend-web telemetry
  ([#760](https://github.com/open-telemetry/opentelemetry-demo/pull/760))
* [chore] update for Mac M2 architecture
  ([#764](https://github.com/open-telemetry/opentelemetry-demo/pull/764))
* [chore] align memory limits with Helm chart
  ([#781](https://github.com/open-telemetry/opentelemetry-demo/pull/781))
* Use an async PHP runtime, bump versions to latest betas
  ([#823](https://github.com/open-telemetry/opentelemetry-demo/pull/823))

## 1.3.0

* Use `frontend-web` as service name for browser/web requests
([#628](https://github.com/open-telemetry/opentelemetry-demo/pull/628))
* Update `quoteservice` to use opentelemetry-php beta release
([#644](https://github.com/open-telemetry/opentelemetry-demo/pull/644))
* Add build for arm64 arch
([#644](https://github.com/open-telemetry/opentelemetry-demo/pull/657))
* Add synthetic attribute flag to front end instrumentation
([#631](https://github.com/open-telemetry/opentelemetry-demo/pull/631))
* Fix the total sum on the cart page
([#633](https://github.com/open-telemetry/opentelemetry-demo/pull/633))
* Add OTel java agent with JMX Metric Insights to kafka
([#654](https://github.com/open-telemetry/opentelemetry-demo/pull/654))
* Add resource detectors to payment service
([#651](https://github.com/open-telemetry/opentelemetry-demo/pull/651))
* Add resource detectors to frontend service
([#648](https://github.com/open-telemetry/opentelemetry-demo/pull/648))
* Add Jaeger-SPM-Config
([#655](https://github.com/open-telemetry/opentelemetry-demo/pull/655))
* Add healthcheck to featureflagservice
([#661](https://github.com/open-telemetry/opentelemetry-demo/pull/661)
* Add resource detectors to checkout service
([#662](https://github.com/open-telemetry/opentelemetry-demo/pull/662))
* Add resource detectors to cart service
([#663](https://github.com/open-telemetry/opentelemetry-demo/pull/663))
* Add `OTEL_RESOURCE_ATTRIBUTES` to docker compose setup
([#664](https://github.com/open-telemetry/opentelemetry-demo/pull/664))
* Update loadgenerator python base image and dependencies
([#669](https://github.com/open-telemetry/opentelemetry-demo/pull/669))
* Add basic metric support to productcatalog service
([#674](https://github.com/open-telemetry/opentelemetry-demo/pull/674))
* Add resource detectors to accounting service
([#676](https://github.com/open-telemetry/opentelemetry-demo/pull/676))
* Add resource detectors to product catalog service
([#677](https://github.com/open-telemetry/opentelemetry-demo/pull/677))
* Add custom metrics to ads service
([#678](https://github.com/open-telemetry/opentelemetry-demo/pull/678))
* Rebuild currency service Dockerfile with alpine
([#687](https://github.com/open-telemetry/opentelemetry-demo/pull/687))
* Remove grpc from loadgenerator
([#688](https://github.com/open-telemetry/opentelemetry-demo/pull/688))
* Update docker-compose services to restart unless stopped
([#690](https://github.com/open-telemetry/opentelemetry-demo/pull/690))
* Use different docker base images for frauddetection service
([#691](https://github.com/open-telemetry/opentelemetry-demo/pull/691))
* Fix payment service version to support temporality environment variable
([#693](https://github.com/open-telemetry/opentelemetry-demo/pull/693))
* Update recommendationservice python base image and dependencies
([#700](https://github.com/open-telemetry/opentelemetry-demo/pull/700))
* Add adServiceFailure feature flag triggering Ad Service errors
([#694](https://github.com/open-telemetry/opentelemetry-demo/pull/694))
* Reduce spans generated from quote service
([#702](https://github.com/open-telemetry/opentelemetry-demo/pull/702))
* Update emailservice Dockerfile to use alpine and multistage build
([#703](https://github.com/open-telemetry/opentelemetry-demo/pull/703))
* Update dockerfile for adservice to use different base images
([#705](https://github.com/open-telemetry/opentelemetry-demo/pull/705))
* Enable exemplar support in the metrics exporter, Prometheus, and Grafana
([#704](https://github.com/open-telemetry/opentelemetry-demo/pull/704))
* Add cross-compilation for shipping service
([#715](https://github.com/open-telemetry/opentelemetry-demo/issues/715))

## 1.2.0

* Change ZipCode data type from int to string
([#587](https://github.com/open-telemetry/opentelemetry-demo/pull/587))
* Pass product's `categories` as an input for the Ad service
([#600](https://github.com/open-telemetry/opentelemetry-demo/pull/600))
* Add HTTP client instrumentation to shippingservice
([#610](https://github.com/open-telemetry/opentelemetry-demo/pull/610))
* Added Kafka, accountingservice and frauddetectionservice for async workflows
([#512](https://github.com/open-telemetry/opentelemetry-demo/pull/457))
* Added support for non-root containers
([#615](https://github.com/open-telemetry/opentelemetry-demo/pull/615))
* Add tracing to Envoy (frontend-proxy)
([#613](https://github.com/open-telemetry/opentelemetry-demo/pull/613))
* Build Kafka image
([#617](https://github.com/open-telemetry/opentelemetry-demo/pull/617))

## v1.1.0

* Replaced PHP-CLI to PHP-Apache for a more realistic service
([#563](https://github.com/open-telemetry/opentelemetry-demo/pull/563))
* Optimize currencyservice build time with parallel build jobs
([#569](https://github.com/open-telemetry/opentelemetry-demo/pull/569))
* Optimize GitHub Builds and fix broken emulation of featureflag
([#536](https://github.com/open-telemetry/opentelemetry-demo/pull/536))
* Add basic metrics support for payment service
([#583](https://github.com/open-telemetry/opentelemetry-demo/pull/583))

## v1.0.0

* Add component owners for adservice Java app by @trask in
  ([519](https://github.com/open-telemetry/opentelemetry-demo/pull/519))
* Add gradle wrapper validation by @trask in
  ([518](https://github.com/open-telemetry/opentelemetry-demo/pull/518))
* fix currency bug by @cartersocha in
  ([522](https://github.com/open-telemetry/opentelemetry-demo/pull/522))
* Final Docs Review by @austinlparker in
  ([515](https://github.com/open-telemetry/opentelemetry-demo/pull/515))
* Front End -> Frontend by @austinlparker in
  ([537](https://github.com/open-telemetry/opentelemetry-demo/pull/537))
* [docs] kubernetes by @puckpuck in
  ([521](https://github.com/open-telemetry/opentelemetry-demo/pull/521))
* bump to v1.0 for release by @austinlparker in
  ([538](https://github.com/open-telemetry/opentelemetry-demo/pull/538))

## v0.7.0-beta

* Update shippingservice to add resource data to spans
([#504](https://github.com/open-telemetry/opentelemetry-demo/pull/504))
* Add Envoy as reverse proxy for all user-facing services
([#508](https://github.com/open-telemetry/opentelemetry-demo/pull/508))
* Envoy: Grafana, Load Generator, Jaeger exposed.
([#513](https://github.com/open-telemetry/opentelemetry-demo/pull/513))
* Added frontend instrumentation exporter custom url
([#512](https://github.com/open-telemetry/opentelemetry-demo/pull/512))

## v0.6.1-beta

* Set resource memory limits for all services
([#460](https://github.com/open-telemetry/opentelemetry-demo/pull/460))
* Added cache scenario to recommendation service
([#455](https://github.com/open-telemetry/opentelemetry-demo/pull/455))
* Update cartservice Dockerfile to support ARM64
([#439](https://github.com/open-telemetry/opentelemetry-demo/pull/439))

## v0.6.0-beta

* Added basic metrics support for recommendation service (Python)
([#416](https://github.com/open-telemetry/opentelemetry-demo/pull/416))
* Added metrics auto-instrumentation + minor metrics refactor for recommendation
 service (Python)
 [#432](https://github.com/open-telemetry/opentelemetry-demo/pull/432)
* Replaced the Jaeger exporter to the OTLP exporter in the OTel Collector
([#435](https://github.com/open-telemetry/opentelemetry-demo/pull/435))

## v0.5.0

* Add custom span and custom span attributes for Feature Flag Service
([#371](https://github.com/open-telemetry/opentelemetry-demo/pull/371))
* Change Cart Service to be async
([#372](https://github.com/open-telemetry/opentelemetry-demo/pull/372))
* Removed Postgres error on startup
([#378](https://github.com/open-telemetry/opentelemetry-demo/pull/378))
* Fixed traffic to Ad and Recommendation Service
([#379](https://github.com/open-telemetry/opentelemetry-demo/pull/379))
* Add dotnet runtime metrics to the Cart Service
([#393](https://github.com/open-telemetry/opentelemetry-demo/pull/393))
* Add dotnet instrumentation libraries to the Cart Service
([#394](https://github.com/open-telemetry/opentelemetry-demo/pull/394))
* Fixed Feature Flag Service error on start up
([#402](https://github.com/open-telemetry/opentelemetry-demo/pull/402))
* Update Checkout Service Go version to 1.19 once OTel Go Metrics require 1.18+
([#409](https://github.com/open-telemetry/opentelemetry-demo/pull/409))
* Added hero scenario metric to Checkout Service on cache leak
([#339](https://github.com/open-telemetry/opentelemetry-demo/pull/339))

## v0.4.0

* Add span events to shipping service
([#344](https://github.com/open-telemetry/opentelemetry-demo/pull/344))
* Add PHP quote service
([#345](https://github.com/open-telemetry/opentelemetry-demo/pull/345))
* Improve initial run time, without a build
([#362](https://github.com/open-telemetry/opentelemetry-demo/pull/362))

## v0.3.0

* Enhanced cart service attributes
([#183](https://github.com/open-telemetry/opentelemetry-demo/pull/183))
* Re-implemented currency service using C++
([#189](https://github.com/open-telemetry/opentelemetry-demo/pull/189))
* Simplified repo name and dropped the '-webstore' suffix in every place
([#225](https://github.com/open-telemetry/opentelemetry-demo/pull/225))
* Added end-to-end tests to each individual service
([#242](https://github.com/open-telemetry/opentelemetry-demo/pull/242))
* Added ability for repo forks to specify additional collector settings
([#246](https://github.com/open-telemetry/opentelemetry-demo/pull/246))
* Add metrics endpoint in adservice to send metrics from java agent
([#237](https://github.com/open-telemetry/opentelemetry-demo/pull/237))
* Support override java agent jar
([#244](https://github.com/open-telemetry/opentelemetry-demo/pull/244))
* Pulling java agent from the Java instrumentation releases instead.
([#253](https://github.com/open-telemetry/opentelemetry-demo/pull/253))
* Added explicit support for Kubernetes.
([#255](https://github.com/open-telemetry/opentelemetry-demo/pull/255))
* Added spanmetrics processor to otelcol
([#212](https://github.com/open-telemetry/opentelemetry-demo/pull/212))
* Added span attributes to shipping service
([#260](https://github.com/open-telemetry/opentelemetry-demo/pull/260))
* Added span attributes to currency service
([#265](https://github.com/open-telemetry/opentelemetry-demo/pull/265))
* Restricted network and port bindings
([#272](https://github.com/open-telemetry/opentelemetry-demo/pull/272))
* Feature Flag Service UI exposed on port 8081
([#273](https://github.com/open-telemetry/opentelemetry-demo/pull/273))
* Reimplemented Frontend app using [Next.js](https://nextjs.org/) Browser client
([#236](https://github.com/open-telemetry/opentelemetry-demo/pull/236))
* Remove set_currency from load generator
([#290](https://github.com/open-telemetry/opentelemetry-demo/pull/290))
* Added Frontend [Cypress](https://www.cypress.io/) E2E tests
([#298](https://github.com/open-telemetry/opentelemetry-demo/pull/298))
* Added baggage support in CurrencyService
([#281](https://github.com/open-telemetry/opentelemetry-demo/pull/281))
* Added error for a specific product based on a feature flag
([#245](https://github.com/open-telemetry/opentelemetry-demo/pull/245))
* Added Frontend Instrumentation
([#293](https://github.com/open-telemetry/opentelemetry-demo/pull/293))
* Add Feature Flags definitions
([#314](https://github.com/open-telemetry/opentelemetry-demo/pull/314))
* Enable Locust loadgen environment variable config options
([#316](https://github.com/open-telemetry/opentelemetry-demo/pull/316))
* Simplified and cleaned up ProductCatalogService
([#317](https://github.com/open-telemetry/opentelemetry-demo/pull/317))
* Updated Product Catalog to Match Astronomy Webstore
([#285](https://github.com/open-telemetry/opentelemetry-demo/pull/285))
* Add Span link for synthetic requests (from load generator)
([#332](https://github.com/open-telemetry/opentelemetry-demo/pull/332))
* Add `synthetic_request=true` baggage to load generator requests
([#331](https://github.com/open-telemetry/opentelemetry-demo/pull/331))

## v0.2.0

* Added feature flag service implementation
([#141](https://github.com/open-telemetry/opentelemetry-demo/pull/141))
* Added additional attributes to productcatalog service
([#143](https://github.com/open-telemetry/opentelemetry-demo/pull/143))
* Added manual instrumentation to ad service
([#150](https://github.com/open-telemetry/opentelemetry-demo/pull/150))
* Added manual instrumentation to email service
([#158](https://github.com/open-telemetry/opentelemetry-demo/pull/158))
* Added basic metric support and Prometheus storage
([#160](https://github.com/open-telemetry/opentelemetry-demo/pull/160))
* Added manual instrumentation to recommendation service
([#163](https://github.com/open-telemetry/opentelemetry-demo/pull/163))
* Added manual instrumentation to checkout service
([#164](https://github.com/open-telemetry/opentelemetry-demo/pull/164))
* Added Grafana service and enhanced metric experience
([#175](https://github.com/open-telemetry/opentelemetry-demo/pull/175))

## v0.1.0

* The initial code base is donated from a
[fork](https://github.com/julianocosta89/opentelemetry-microservices-demo) of
the [Google microservices
demo](https://github.com/GoogleCloudPlatform/microservices-demo) with express
knowledge of the owners. The pre-existing copyrights will remain. Any future
significant modifications will be credited to OpenTelemetry Authors.
* Added feature flag service protos
([#26](https://github.com/open-telemetry/opentelemetry-demo/pull/26))
* Added span attributes to frontend service
([#82](https://github.com/open-telemetry/opentelemetry-demo/pull/82))
* Rewrote shipping service in Rust
([#35](https://github.com/open-telemetry/opentelemetry-demo/issues/35))
