module github.com/opentelemetry/opentelemetry-demo/src/product-catalog

go 1.26.0

require (
	github.com/XSAM/otelsql v0.44.0
	github.com/lib/pq v1.12.3
	github.com/open-feature/go-sdk v1.20.1
	github.com/open-feature/go-sdk-contrib/hooks/open-telemetry v0.3.8
	github.com/open-feature/go-sdk-contrib/providers/flagd v0.8.1
	github.com/open-feature/go-sdk-contrib/providers/ofrep v0.1.7
	github.com/open-telemetry/opamp-go v0.25.0
	go.opentelemetry.io/contrib/bridges/otelslog v0.21.1
	go.opentelemetry.io/contrib/instrumentation/google.golang.org/grpc/otelgrpc v0.73.0
	go.opentelemetry.io/contrib/instrumentation/runtime v0.73.0
	go.opentelemetry.io/otel v1.48.0
	go.opentelemetry.io/otel/exporters/otlp/otlplog/otlploghttp v0.24.0
	go.opentelemetry.io/otel/exporters/otlp/otlpmetric/otlpmetrichttp v1.48.0
	go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracehttp v1.48.0
	go.opentelemetry.io/otel/log/global v1.48.0
	go.opentelemetry.io/otel/metric v1.48.0
	go.opentelemetry.io/otel/sdk v1.48.0
	go.opentelemetry.io/otel/sdk/log v1.48.0
	go.opentelemetry.io/otel/sdk/metric v1.48.0
	go.opentelemetry.io/otel/trace v1.48.0
	google.golang.org/grpc v1.86.0
	google.golang.org/protobuf v1.36.12
)

require (
	buf.build/gen/go/open-feature/flagd/connectrpc/go v1.21.0-20260824202443-4824facda674.1 // indirect
	buf.build/gen/go/open-feature/flagd/grpc/go v1.6.2-20260824202443-4824facda674.1 // indirect
	buf.build/gen/go/open-feature/flagd/protocolbuffers/go v1.36.12-20260824202443-4824facda674.2 // indirect
	connectrpc.com/connect v1.21.1 // indirect
	connectrpc.com/connect/v2 v2.2.0 // indirect
	connectrpc.com/otelconnect v0.12.1 // indirect
	github.com/cenkalti/backoff/v4 v4.3.0 // indirect
	github.com/cenkalti/backoff/v7 v7.0.3 // indirect
	github.com/cespare/xxhash/v2 v2.3.0 // indirect
	github.com/coder/websocket v1.8.15 // indirect
	github.com/diegoholiveira/jsonlogic/v3 v3.12.1 // indirect
	github.com/elastic/proxy-connect-dialer-go v0.1.1 // indirect
	github.com/fsnotify/fsnotify v1.10.1 // indirect
	github.com/fxamacker/cbor/v2 v2.10.0 // indirect
	github.com/go-logr/logr v1.4.4 // indirect
	github.com/go-logr/stdr v1.2.2 // indirect
	github.com/google/uuid v1.6.0 // indirect
	github.com/gorilla/websocket v1.5.4-0.20250319132907-e064f32e3674 // indirect
	github.com/grpc-ecosystem/grpc-gateway/v2 v2.34.0 // indirect
	github.com/hashicorp/go-immutable-radix v1.3.1 // indirect
	github.com/hashicorp/go-memdb v1.3.5 // indirect
	github.com/hashicorp/golang-lru v1.0.2 // indirect
	github.com/hashicorp/golang-lru/v2 v2.0.7 // indirect
	github.com/open-feature/flagd-schemas v0.2.15 // indirect
	github.com/open-feature/flagd/core v0.19.3 // indirect
	github.com/santhosh-tekuri/jsonschema/v6 v6.0.3 // indirect
	github.com/stretchr/testify v1.12.1 // indirect
	github.com/twmb/murmur3 v1.2.2 // indirect
	github.com/x448/float16 v0.8.4 // indirect
	go.opentelemetry.io/auto/sdk v1.2.2 // indirect
	go.opentelemetry.io/otel/exporters/otlp/otlptrace v1.48.0 // indirect
	go.opentelemetry.io/otel/log v1.48.0 // indirect
	go.opentelemetry.io/otel/metric/x v0.70.0 // indirect
	go.opentelemetry.io/proto/otlp v1.12.0 // indirect
	go.opentelemetry.io/proto/slim/otlp v1.12.0 // indirect
	go.uber.org/mock v0.6.0 // indirect
	go.uber.org/multierr v1.11.0 // indirect
	go.uber.org/zap v1.28.0 // indirect
	go.yaml.in/yaml/v3 v3.0.6 // indirect
	golang.org/x/exp v0.0.0-20261128033645-f63ec7c7eed0 // indirect
	golang.org/x/mod v0.44.0 // indirect
	golang.org/x/net v0.65.0 // indirect
	golang.org/x/sys v0.51.0 // indirect
	golang.org/x/text v0.45.0 // indirect
	google.golang.org/genproto/googleapis/api v0.0.0-20261208174415-ec42e8b014cb // indirect
	google.golang.org/genproto/googleapis/rpc v0.0.0-20261208174415-ec42e8b014cb // indirect
	google.golang.org/grpc/cmd/protoc-gen-go-grpc v1.6.2 // indirect
	gopkg.in/yaml.v3 v3.0.1 // indirect
)

tool (
	google.golang.org/grpc/cmd/protoc-gen-go-grpc
	google.golang.org/protobuf/cmd/protoc-gen-go
)
