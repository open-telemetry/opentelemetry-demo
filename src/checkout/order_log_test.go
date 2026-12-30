// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0
package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"strings"
	"testing"
	"time"

	"github.com/IBM/sarama"
	"github.com/open-feature/go-sdk/openfeature"
	"go.opentelemetry.io/otel"
	sdktrace "go.opentelemetry.io/otel/sdk/trace"
	"go.opentelemetry.io/otel/sdk/trace/tracetest"
	"google.golang.org/grpc"

	flags "github.com/open-telemetry/opentelemetry-demo/src/checkout/flags"
	pb "github.com/open-telemetry/opentelemetry-demo/src/checkout/genproto/oteldemo"
	"github.com/open-telemetry/opentelemetry-demo/src/checkout/kafka"
)

// fakeProducer hands every message back as delivered and closes its input on
// AsyncClose, as sarama's producer does.
type fakeProducer struct {
	sarama.AsyncProducer
	input     chan *sarama.ProducerMessage
	successes chan *sarama.ProducerMessage
	errors    chan *sarama.ProducerError
}

func newFakeProducer() *fakeProducer {
	p := &fakeProducer{
		input:     make(chan *sarama.ProducerMessage),
		successes: make(chan *sarama.ProducerMessage),
		errors:    make(chan *sarama.ProducerError),
	}
	go func() {
		for msg := range p.input {
			p.successes <- msg
		}
		close(p.successes)
		close(p.errors)
	}()
	return p
}

func (p *fakeProducer) Input() chan<- *sarama.ProducerMessage     { return p.input }
func (p *fakeProducer) Successes() <-chan *sarama.ProducerMessage { return p.successes }
func (p *fakeProducer) Errors() <-chan *sarama.ProducerError      { return p.errors }

func (p *fakeProducer) AsyncClose() {
	close(p.input)
}

func TestKafkaOverloadSimulationLog(t *testing.T) {
	var buf bytes.Buffer
	oldLogger, oldTracer, oldFlag := logger, tracer, flags.KafkaQueueProblems.Value
	logger = slog.New(slog.NewJSONHandler(&buf, nil))
	tracer = otel.Tracer("checkout-test")
	flags.KafkaQueueProblems.Value = func(context.Context, openfeature.EvaluationContext) int64 { return 1 }
	t.Cleanup(func() {
		logger, tracer, flags.KafkaQueueProblems.Value = oldLogger, oldTracer, oldFlag
	})

	producer := kafka.NewProducer(newFakeProducer(), logger)
	t.Cleanup(func() {
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		producer.Shutdown(ctx)
	})
	cs := &checkout{KafkaProducerClient: producer}
	cs.sendToPostProcessor(context.Background(), &pb.OrderResult{OrderId: "test-order"})

	output := buf.String()
	if !strings.Contains(output, `"demo.kafka.producer.simulated_messages":1`) {
		t.Errorf("simulation count missing from log: %s", output)
	}
	if strings.Contains(output, "queue full") || strings.Contains(output, "queued_messages") {
		t.Errorf("simulation was logged as measured queue saturation: %s", output)
	}
}

type fakeCart struct {
	pb.CartServiceClient
	emptyErr   error
	emptyCalls int
}

func (f *fakeCart) GetCart(_ context.Context, _ *pb.GetCartRequest, _ ...grpc.CallOption) (*pb.Cart, error) {
	return &pb.Cart{Items: []*pb.CartItem{{ProductId: "p1", Quantity: 1}}}, nil
}

func (f *fakeCart) EmptyCart(_ context.Context, _ *pb.EmptyCartRequest, _ ...grpc.CallOption) (*pb.Empty, error) {
	f.emptyCalls++
	return &pb.Empty{}, f.emptyErr
}

type fakeCatalog struct{ pb.ProductCatalogServiceClient }

func (fakeCatalog) GetProduct(_ context.Context, _ *pb.GetProductRequest, _ ...grpc.CallOption) (*pb.Product, error) {
	return &pb.Product{PriceUsd: &pb.Money{CurrencyCode: "USD", Units: 1}}, nil
}

type fakeCurrency struct{ pb.CurrencyServiceClient }

func (fakeCurrency) Convert(_ context.Context, r *pb.CurrencyConversionRequest, _ ...grpc.CallOption) (*pb.Money, error) {
	return r.GetFrom(), nil
}

type fakePayment struct{ pb.PaymentServiceClient }

func (fakePayment) Charge(_ context.Context, _ *pb.ChargeRequest, _ ...grpc.CallOption) (*pb.ChargeResponse, error) {
	return nil, errors.New("card declined")
}

type fakePaymentOK struct{ pb.PaymentServiceClient }

func (fakePaymentOK) Charge(_ context.Context, _ *pb.ChargeRequest, _ ...grpc.CallOption) (*pb.ChargeResponse, error) {
	return &pb.ChargeResponse{TransactionId: "tx-1"}, nil
}

func TestPlaceOrderSuccessLogsOrderSummary(t *testing.T) {
	var buf bytes.Buffer
	prevTracer := tracer
	tracer = otel.Tracer("checkout-test")
	defer func() { tracer = prevTracer }()
	prev := logger
	logger = slog.New(slog.NewJSONHandler(&buf, nil))
	defer func() { logger = prev }()

	client := &http.Client{
		Transport: roundTripperFunc(func(req *http.Request) (*http.Response, error) {
			body, _ := json.Marshal(map[string]any{
				"cost_usd":    map[string]any{"currency_code": "USD", "units": 1},
				"tracking_id": "ship-1",
			})
			return &http.Response{
				StatusCode: http.StatusOK,
				Body:       io.NopCloser(strings.NewReader(string(body))),
				Header:     make(http.Header),
				Request:    req,
			}, nil
		}),
	}
	cs := &checkout{
		shippingSvcAddr:         "http://shipping.test",
		httpClient:              client,
		cartSvcClient:           &fakeCart{},
		productCatalogSvcClient: fakeCatalog{},
		currencySvcClient:       fakeCurrency{},
		paymentSvcClient:        fakePaymentOK{},
	}
	if _, err := cs.PlaceOrder(context.Background(), &pb.PlaceOrderRequest{UserId: "user-1", UserCurrency: "USD"}); err != nil {
		t.Fatalf("PlaceOrder() error = %v, want nil", err)
	}
	var found map[string]any
	for _, line := range strings.Split(strings.TrimSpace(buf.String()), "\n") {
		var rec map[string]any
		if json.Unmarshal([]byte(line), &rec) != nil {
			continue
		}
		if msg, _ := rec["msg"].(string); strings.HasPrefix(msg, "Order placed: ") {
			found = rec
		}
	}
	if found == nil {
		t.Fatalf("no 'Order placed' log in output: %s", buf.String())
	}
	if found["user.id"] != "user-1" {
		t.Errorf("user.id = %v, want user-1", found["user.id"])
	}
	if id, _ := found["demo.order.id"].(string); id == "" {
		t.Errorf("demo.order.id missing from log: %v", found)
	}
	if msg, _ := found["msg"].(string); !strings.Contains(msg, "1 distinct items") {
		t.Errorf("summary does not identify distinct items: %s", msg)
	}
}

func TestPlaceOrderChargeFailureLogsUserIDAndError(t *testing.T) {
	var buf bytes.Buffer
	prevTracer := tracer
	tracer = otel.Tracer("checkout-test")
	defer func() { tracer = prevTracer }()
	prev := logger
	logger = slog.New(slog.NewJSONHandler(&buf, nil))
	defer func() { logger = prev }()

	client := &http.Client{
		Transport: roundTripperFunc(func(req *http.Request) (*http.Response, error) {
			body, _ := json.Marshal(map[string]any{"cost_usd": map[string]any{"currency_code": "USD", "units": 1}})
			return &http.Response{
				StatusCode: http.StatusOK,
				Body:       io.NopCloser(strings.NewReader(string(body))),
				Header:     make(http.Header),
				Request:    req,
			}, nil
		}),
	}
	cs := &checkout{
		shippingSvcAddr:         "http://shipping.test",
		httpClient:              client,
		cartSvcClient:           &fakeCart{},
		productCatalogSvcClient: fakeCatalog{},
		currencySvcClient:       fakeCurrency{},
		paymentSvcClient:        fakePayment{},
	}

	_, err := cs.PlaceOrder(context.Background(), &pb.PlaceOrderRequest{UserId: "user-1", UserCurrency: "USD"})
	if err == nil {
		t.Fatal("PlaceOrder() error = nil, want charge failure")
	}

	var found map[string]any
	for _, line := range strings.Split(strings.TrimSpace(buf.String()), "\n") {
		var rec map[string]any
		if json.Unmarshal([]byte(line), &rec) != nil {
			continue
		}
		if msg, _ := rec["msg"].(string); strings.HasPrefix(msg, "failed to charge card: ") {
			found = rec
		}
	}
	if found == nil {
		t.Fatalf("no 'failed to charge card' log in output: %s", buf.String())
	}
	if found["user.id"] != "user-1" {
		t.Errorf("user.id = %v, want user-1", found["user.id"])
	}
	if _, ok := found["error"]; !ok {
		t.Errorf("error attribute missing from log: %v", found)
	}
}

func placeOrderTestClient() *http.Client {
	return &http.Client{
		Transport: roundTripperFunc(func(req *http.Request) (*http.Response, error) {
			body, _ := json.Marshal(map[string]any{
				"cost_usd":    map[string]any{"currency_code": "USD", "units": 1},
				"tracking_id": "ship-1",
			})
			return &http.Response{
				StatusCode: http.StatusOK,
				Body:       io.NopCloser(strings.NewReader(string(body))),
				Header:     make(http.Header),
				Request:    req,
			}, nil
		}),
	}
}

func exceptionEvents(spans []sdktrace.ReadOnlySpan) int {
	var n int
	for _, s := range spans {
		for _, e := range s.Events() {
			if e.Name == "exception" {
				n++
			}
		}
	}
	return n
}

func TestPlaceOrderEmptyCartOutcome(t *testing.T) {
	tests := []struct {
		name          string
		emptyErr      error
		wantException bool
		wantWarning   bool
	}{
		{name: "empty cart success stays silent"},
		{name: "empty cart failure is recorded and logged", emptyErr: errors.New("cart unavailable"), wantException: true, wantWarning: true},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var buf bytes.Buffer
			recorder := tracetest.NewSpanRecorder()
			tp := sdktrace.NewTracerProvider(sdktrace.WithSpanProcessor(recorder))
			prevTracer := tracer
			tracer = tp.Tracer("checkout-test")
			defer func() { tracer = prevTracer }()
			prev := logger
			logger = slog.New(slog.NewJSONHandler(&buf, nil))
			defer func() { logger = prev }()

			cart := &fakeCart{emptyErr: tt.emptyErr}
			cs := &checkout{
				shippingSvcAddr:         "http://shipping.test",
				httpClient:              placeOrderTestClient(),
				cartSvcClient:           cart,
				productCatalogSvcClient: fakeCatalog{},
				currencySvcClient:       fakeCurrency{},
				paymentSvcClient:        fakePaymentOK{},
			}

			ctx, span := tp.Tracer("checkout-test").Start(context.Background(), "PlaceOrder")
			resp, err := cs.PlaceOrder(ctx, &pb.PlaceOrderRequest{UserId: "user-1", UserCurrency: "USD"})
			span.End()

			if err != nil {
				t.Fatalf("PlaceOrder() error = %v, want nil", err)
			}
			if resp.GetOrder().GetOrderId() == "" {
				t.Fatal("PlaceOrder() returned empty order id")
			}
			if cart.emptyCalls != 1 {
				t.Fatalf("EmptyCart calls = %d, want 1", cart.emptyCalls)
			}
			if got := exceptionEvents(recorder.Ended()); (got > 0) != tt.wantException {
				t.Errorf("exception events = %d, wantException = %v", got, tt.wantException)
			}

			var warning map[string]any
			for _, line := range strings.Split(strings.TrimSpace(buf.String()), "\n") {
				var rec map[string]any
				if json.Unmarshal([]byte(line), &rec) != nil {
					continue
				}
				if msg, _ := rec["msg"].(string); strings.HasPrefix(msg, "order placed but cart could not be emptied") {
					warning = rec
				}
			}
			if tt.wantWarning {
				if warning == nil {
					t.Fatalf("no cart-emptying warning in logs: %s", buf.String())
				}
				if warning["user.id"] != "user-1" {
					t.Errorf("user.id = %v, want user-1", warning["user.id"])
				}
				if id, _ := warning["demo.order.id"].(string); id == "" {
					t.Errorf("demo.order.id missing from warning: %v", warning)
				}
				if _, ok := warning["error"]; !ok {
					t.Errorf("error attribute missing from warning: %v", warning)
				}
			} else if warning != nil {
				t.Errorf("unexpected cart-emptying warning: %v", warning)
			}
		})
	}
}

func TestPlaceOrderPaymentFailureSkipsEmptyCart(t *testing.T) {
	var buf bytes.Buffer
	prevTracer := tracer
	tracer = otel.Tracer("checkout-test")
	defer func() { tracer = prevTracer }()
	prev := logger
	logger = slog.New(slog.NewJSONHandler(&buf, nil))
	defer func() { logger = prev }()

	cart := &fakeCart{}
	cs := &checkout{
		shippingSvcAddr:         "http://shipping.test",
		httpClient:              placeOrderTestClient(),
		cartSvcClient:           cart,
		productCatalogSvcClient: fakeCatalog{},
		currencySvcClient:       fakeCurrency{},
		paymentSvcClient:        fakePayment{},
	}

	resp, err := cs.PlaceOrder(context.Background(), &pb.PlaceOrderRequest{UserId: "user-1", UserCurrency: "USD"})
	if err == nil {
		t.Fatal("PlaceOrder() error = nil, want charge failure")
	}
	if resp != nil {
		t.Fatalf("PlaceOrder() returned response on payment failure: %+v", resp)
	}
	if cart.emptyCalls != 0 {
		t.Fatalf("EmptyCart calls = %d, want 0 on payment failure", cart.emptyCalls)
	}
}
