// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0
package main

import (
	"context"
	"fmt"
	"io"
	"log/slog"
	"net"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/open-feature/go-sdk/openfeature"
	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"
	"google.golang.org/grpc/health"
	healthpb "google.golang.org/grpc/health/grpc_health_v1"

	pb "github.com/open-telemetry/opentelemetry-demo/src/checkout/genproto/oteldemo"
)

type roundTripperFunc func(*http.Request) (*http.Response, error)

func (fn roundTripperFunc) RoundTrip(req *http.Request) (*http.Response, error) {
	return fn(req)
}

func TestSendOrderConfirmationHasBoundedTimeout(t *testing.T) {
	client := &http.Client{
		Transport: roundTripperFunc(func(req *http.Request) (*http.Response, error) {
			deadline, ok := req.Context().Deadline()
			if !ok {
				return nil, fmt.Errorf("email request context has no deadline")
			}

			remaining := time.Until(deadline)
			if remaining <= 0 || remaining > time.Second {
				return nil, fmt.Errorf("email request timeout = %v, want at most %v", remaining, time.Second)
			}

			return &http.Response{
				StatusCode: http.StatusOK,
				Body:       io.NopCloser(strings.NewReader("")),
				Header:     make(http.Header),
				Request:    req,
			}, nil
		}),
	}
	cs := &checkout{
		emailSvcAddr: "http://email.test",
		httpClient:   client,
	}

	err := cs.sendOrderConfirmation(context.Background(), "test@example.com", &pb.OrderResult{})
	if err != nil {
		t.Fatalf("sendOrderConfirmation() error = %v", err)
	}
}

func TestHealthCheck(t *testing.T) {
	cs := &checkout{}
	resp, err := cs.Check(context.Background(), &healthpb.HealthCheckRequest{})
	if err != nil {
		t.Fatalf("unexpected error from Check: %v", err)
	}
	if resp.GetStatus() != healthpb.HealthCheckResponse_SERVING {
		t.Errorf("expected SERVING status, got %v", resp.GetStatus())
	}
}

func TestServerStartupAndGracefulStop(t *testing.T) {
	lis, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatalf("failed to listen on ephemeral port: %v", err)
	}

	srv := grpc.NewServer()
	svc := &checkout{}
	pb.RegisterCheckoutServiceServer(srv, svc)

	healthcheck := health.NewServer()
	healthpb.RegisterHealthServer(srv, healthcheck)

	serverErrCh := make(chan error, 1)
	go func() {
		serverErrCh <- srv.Serve(lis)
	}()

	conn, err := grpc.NewClient(lis.Addr().String(), grpc.WithTransportCredentials(insecure.NewCredentials()))
	if err != nil {
		t.Fatalf("failed to connect to test server: %v", err)
	}
	defer conn.Close()

	client := healthpb.NewHealthClient(conn)
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()

	resp, err := client.Check(ctx, &healthpb.HealthCheckRequest{})
	if err != nil {
		t.Fatalf("health check failed on test server: %v", err)
	}
	if resp.GetStatus() != healthpb.HealthCheckResponse_SERVING {
		t.Errorf("expected SERVING, got %v", resp.GetStatus())
	}

	stoppedCh := make(chan struct{})
	go func() {
		srv.GracefulStop()
		close(stoppedCh)
	}()

	select {
	case <-stoppedCh:
		// Graceful stop completed
	case <-time.After(5 * time.Second):
		t.Fatal("GracefulStop timed out")
	}

	select {
	case err := <-serverErrCh:
		if err != nil && err != grpc.ErrServerStopped {
			t.Errorf("unexpected server exit error: %v", err)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("server did not exit after GracefulStop")
	}
}

func TestMustCreateKafkaProducerPanicsOnInvalidSecurityConfig(t *testing.T) {
	t.Setenv("KAFKA_SECURITY_PROTOCOL", "TLS")

	defer func() {
		r := recover()
		if r == nil {
			t.Fatal("mustCreateKafkaProducer did not panic on invalid KAFKA_SECURITY_PROTOCOL")
		}
		if msg, ok := r.(string); !ok || !strings.Contains(msg, "kafka producer") {
			t.Fatalf("mustCreateKafkaProducer panicked with %v, want kafka producer error", r)
		}
	}()

	mustCreateKafkaProducer([]string{"localhost:9092"}, slog.New(slog.NewTextHandler(io.Discard, nil)))
}

func TestNewFeatureFlagProvider(t *testing.T) {
	tests := []struct {
		name         string
		protocol     string
		wantProvider string
		wantError    bool
	}{
		{name: "default is grpc", protocol: "", wantProvider: "flagd"},
		{name: "explicit grpc", protocol: "grpc", wantProvider: "flagd"},
		{name: "ofrep", protocol: "ofrep", wantProvider: "OpenFeature Remote Evaluation Protocol Provider"},
		{name: "uppercase ofrep", protocol: "OFREP", wantProvider: "OpenFeature Remote Evaluation Protocol Provider"},
		{name: "invalid", protocol: "bogus", wantError: true},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			t.Setenv("FLAGD_PROTOCOL", tt.protocol)
			t.Setenv("OFREP_ENDPOINT", "http://flagd:8016")
			provider, err := newFeatureFlagProvider()
			if tt.wantError {
				if err == nil {
					t.Fatal("expected error for invalid FLAGD_PROTOCOL")
				}
				return
			}
			if err != nil {
				t.Fatalf("unexpected error: %v", err)
			}
			if got := provider.Metadata().Name; got != tt.wantProvider {
				t.Fatalf("provider = %q, want %q", got, tt.wantProvider)
			}
		})
	}
}

func TestNewFeatureFlagProviderOfrepMissingEndpoint(t *testing.T) {
	t.Setenv("FLAGD_PROTOCOL", "ofrep")
	t.Setenv("OFREP_ENDPOINT", "")
	if _, err := newFeatureFlagProvider(); err == nil {
		t.Fatal("expected error when OFREP_ENDPOINT is empty")
	}
}

func TestNewFeatureFlagProviderOfrepEndpoint(t *testing.T) {
	for _, suffix := range []string{"", "/"} {
		t.Run("suffix "+suffix, func(t *testing.T) {
			var gotPath string
			srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				gotPath = r.URL.Path
				http.NotFound(w, r)
			}))
			defer srv.Close()

			t.Setenv("FLAGD_PROTOCOL", "ofrep")
			t.Setenv("OFREP_ENDPOINT", srv.URL+suffix)
			provider, err := newFeatureFlagProvider()
			if err != nil {
				t.Fatalf("unexpected error: %v", err)
			}
			provider.BooleanEvaluation(context.Background(), "some-flag", false, openfeature.FlattenedContext{})
			if want := "/ofrep/v1/evaluate/flags/some-flag"; gotPath != want {
				t.Fatalf("request path = %q, want %q", gotPath, want)
			}
		})
	}
}
