// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0
package main

import (
	"bytes"
	"context"
	"log/slog"
	"strings"
	"testing"
	"time"

	"github.com/IBM/sarama"
	"go.opentelemetry.io/otel"

	pb "github.com/open-telemetry/opentelemetry-demo/src/checkout/genproto/oteldemo"
	"github.com/open-telemetry/opentelemetry-demo/src/checkout/kafka"
)

// unresponsiveProducer accepts every message but never reports a result, like
// a broker whose connection stays open while it does not answer.
type unresponsiveProducer struct {
	sarama.AsyncProducer
	input     chan *sarama.ProducerMessage
	successes chan *sarama.ProducerMessage
	errors    chan *sarama.ProducerError
}

func newUnresponsiveProducer() *unresponsiveProducer {
	return &unresponsiveProducer{
		input:     make(chan *sarama.ProducerMessage, 10),
		successes: make(chan *sarama.ProducerMessage),
		errors:    make(chan *sarama.ProducerError),
	}
}

func (p *unresponsiveProducer) Input() chan<- *sarama.ProducerMessage     { return p.input }
func (p *unresponsiveProducer) Successes() <-chan *sarama.ProducerMessage { return p.successes }
func (p *unresponsiveProducer) Errors() <-chan *sarama.ProducerError      { return p.errors }

func (p *unresponsiveProducer) AsyncClose() {
	close(p.successes)
	close(p.errors)
}

func TestSendToPostProcessorReturnsWhenKafkaDoesNotAnswer(t *testing.T) {
	var buf bytes.Buffer
	oldLogger, oldTracer, oldTimeout := logger, tracer, kafkaSendTimeout
	logger = slog.New(slog.NewJSONHandler(&buf, nil))
	tracer = otel.Tracer("checkout-test")
	kafkaSendTimeout = 100 * time.Millisecond
	t.Cleanup(func() {
		logger, tracer, kafkaSendTimeout = oldLogger, oldTracer, oldTimeout
	})

	producer := kafka.NewProducer(newUnresponsiveProducer(), logger)
	t.Cleanup(func() {
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		producer.Shutdown(ctx)
	})
	cs := &checkout{KafkaProducerClient: producer}

	done := make(chan struct{})
	start := time.Now()
	go func() {
		cs.sendToPostProcessor(context.Background(), &pb.OrderResult{OrderId: "test-order"})
		close(done)
	}()
	select {
	case <-done:
	case <-time.After(5 * time.Second):
		t.Fatal("sendToPostProcessor did not return while Kafka was not answering")
	}
	if elapsed := time.Since(start); elapsed < kafkaSendTimeout {
		t.Errorf("sendToPostProcessor returned after %v, before the %v send timeout", elapsed, kafkaSendTimeout)
	}

	output := buf.String()
	if !strings.Contains(output, "Kafka did not answer in time") || !strings.Contains(output, "context deadline exceeded") {
		t.Errorf("ErrInFlight warning missing from log: %s", output)
	}
	if strings.Contains(output, "queued for retry") {
		t.Errorf("message still in flight was queued for retry: %s", output)
	}
}

func TestGetKafkaSendTimeout(t *testing.T) {
	for _, tc := range []struct {
		value string
		want  time.Duration
		warn  bool
	}{
		{"", defaultKafkaSendTimeout, false},
		{"500", 500 * time.Millisecond, false},
		{"0", defaultKafkaSendTimeout, true},
		{"-1", defaultKafkaSendTimeout, true},
		{"3s", defaultKafkaSendTimeout, true},
	} {
		t.Run(tc.value, func(t *testing.T) {
			t.Setenv("KAFKA_SEND_TIMEOUT_MS", tc.value)
			var logs bytes.Buffer
			if got := getKafkaSendTimeout(slog.New(slog.NewTextHandler(&logs, nil))); got != tc.want {
				t.Errorf("getKafkaSendTimeout() = %v, want %v", got, tc.want)
			}
			if warned := strings.Contains(logs.String(), "Invalid KAFKA_SEND_TIMEOUT_MS"); warned != tc.warn {
				t.Errorf("warning logged = %v, want %v, logs:\n%s", warned, tc.warn, logs.String())
			}
		})
	}
}
