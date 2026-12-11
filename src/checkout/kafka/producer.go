// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0
package kafka

import (
	"context"
	"crypto/tls"
	"errors"
	"fmt"
	"log/slog"
	"os"
	"slices"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/IBM/sarama"
	"github.com/xdg-go/scram"
	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/codes"
	"go.opentelemetry.io/otel/propagation"
	semconv "go.opentelemetry.io/otel/semconv/v1.24.0"
	"go.opentelemetry.io/otel/trace"
)

var (
	Topic           = getTopic()
	ProtocolVersion = sarama.V3_0_0_0

	// ErrInFlight is returned by Send when ctx is done before Kafka answered.
	// The result is logged when it arrives, and the message is queued for
	// retry if it failed.
	ErrInFlight = errors.New("no answer from Kafka yet, the message is still in flight")

	errQueuedBehind = errors.New("not sent, earlier messages are still queued for retry")
)

const (
	defaultRetryQueueSize = 1000
	maxRetryBackoff       = 10 * time.Second
)

func getTopic() string {
	if topic := os.Getenv("KAFKA_TOPIC"); topic != "" {
		return topic
	}
	return "orders"
}

func getRetryQueueSize(logger *slog.Logger) int {
	if v := os.Getenv("KAFKA_RETRY_QUEUE_SIZE"); v != "" {
		if size, err := strconv.Atoi(v); err == nil && size >= 0 {
			return size
		}
		logger.Warn(fmt.Sprintf("Invalid KAFKA_RETRY_QUEUE_SIZE %q, using %d", v, defaultRetryQueueSize))
	}
	return defaultRetryQueueSize
}

type saramaLogger struct {
	logger *slog.Logger
}

func (l *saramaLogger) Printf(format string, v ...interface{}) {
	l.logger.Info(fmt.Sprintf(format, v...))
}
func (l *saramaLogger) Println(v ...interface{}) {
	l.logger.Info(fmt.Sprint(v...))
}
func (l *saramaLogger) Print(v ...interface{}) {
	l.logger.Info(fmt.Sprint(v...))
}

func CreateKafkaProducer(brokers []string, logger *slog.Logger) (*Producer, error) {
	// Set the logger for sarama to use.
	sarama.Logger = &saramaLogger{logger: logger}

	saramaConfig := sarama.NewConfig()
	saramaConfig.Producer.Return.Successes = true
	saramaConfig.Producer.Return.Errors = true
	saramaConfig.Producer.RequiredAcks = sarama.WaitForLocal
	// Fetch metadata on first use, not when the producer is created, so that the
	// producer can be created while Kafka is not reachable yet. Until Kafka is
	// up, sends fail and are queued for retry.
	saramaConfig.Metadata.Full = false

	saramaConfig.Version = ProtocolVersion

	if err := configureSecurity(saramaConfig); err != nil {
		return nil, err
	}

	producer, err := sarama.NewAsyncProducer(brokers, saramaConfig)
	if err != nil {
		return nil, err
	}
	return NewProducer(producer, logger), nil
}

// NewProducer wraps producer, which must return successes, in a Producer that
// keeps undelivered messages for retry. The size of the retry queue comes from
// KAFKA_RETRY_QUEUE_SIZE.
func NewProducer(producer sarama.AsyncProducer, logger *slog.Logger) *Producer {
	return newProducer(producer, getRetryQueueSize(logger), time.Second, logger)
}

// Producer gives each message sent with Send its own delivery result. Messages
// that could not be delivered are kept in a bounded queue and retried in the
// background. When the queue is full, the oldest message is dropped.
type Producer struct {
	sarama.AsyncProducer
	logger       *slog.Logger
	queueSize    int
	retryBackoff time.Duration
	wake         chan struct{}
	stop         chan struct{} // closed by Shutdown
	retryDone    chan struct{} // closed when retryQueued returns
	resultsDone  chan struct{} // closed when dispatchResults returns

	mu        sync.Mutex
	queue     []*sarama.ProducerMessage
	resending bool // a message taken from the queue is being resent
	closed    bool // set by Shutdown, nothing is taken from the queue after it

	// untracked counts the SendUntracked calls in progress.
	untracked sync.WaitGroup
}

func newProducer(producer sarama.AsyncProducer, queueSize int, retryBackoff time.Duration, logger *slog.Logger) *Producer {
	p := &Producer{
		AsyncProducer: producer,
		logger:        logger,
		queueSize:     queueSize,
		retryBackoff:  retryBackoff,
		wake:          make(chan struct{}, 1),
		stop:          make(chan struct{}),
		retryDone:     make(chan struct{}),
		resultsDone:   make(chan struct{}),
	}
	go p.dispatchResults()
	go p.retryQueued()
	return p
}

// Send hands msg to Kafka and waits for its result. If msg cannot be delivered,
// it is queued for retry and Send returns the error. While earlier messages are
// queued for retry, msg is queued behind them without being sent, so that it
// cannot overtake them, and Send returns at once. If ctx is done before msg
// was handed over, msg is queued and Send returns ctx.Err(). If ctx is done
// while msg is in flight, Send returns an error that wraps ErrInFlight and
// ctx.Err(), and the late result is handled by awaitLateResult.
func (p *Producer) Send(ctx context.Context, msg *sarama.ProducerMessage) error {
	if p.enqueueBehind(msg) {
		return errQueuedBehind
	}
	result := make(chan error, 1)
	msg.Metadata = result
	select {
	case p.Input() <- msg:
	case <-ctx.Done():
		p.enqueue(msg)
		return ctx.Err()
	}
	select {
	case err := <-result:
		if err != nil {
			p.enqueueUnlessPermanent(msg, err)
		}
		return err
	case <-ctx.Done():
		go p.awaitLateResult(msg, result)
		return fmt.Errorf("%w: %w", ErrInFlight, ctx.Err())
	}
}

// SendUntracked hands msg to Kafka without waiting for its result and without
// keeping it for retry. It is meant for the extra messages of the
// kafkaQueueProblems feature flag. Once Shutdown has stopped waiting for its
// last attempt to deliver the queued messages, it returns false without sending
// msg, so that it never sends on the input that AsyncClose closes. It reports
// whether msg was handed to Kafka.
func (p *Producer) SendUntracked(msg *sarama.ProducerMessage) bool {
	p.mu.Lock()
	if p.closed {
		p.mu.Unlock()
		return false
	}
	p.untracked.Add(1)
	p.mu.Unlock()
	defer p.untracked.Done()
	select {
	case p.Input() <- msg:
		return true
	case <-p.stop:
		return false
	}
}

// awaitLateResult logs the result of a message whose Send returned before Kafka
// answered, and queues the message if it failed.
func (p *Producer) awaitLateResult(msg *sarama.ProducerMessage, result <-chan error) {
	if err := <-result; err != nil {
		p.logger.ErrorContext(messageContext(msg), fmt.Sprintf("Failed to write message after the context ended: %v", err))
		p.enqueueUnlessPermanent(msg, err)
		return
	}
	p.logger.InfoContext(messageContext(msg), fmt.Sprintf("Delivered Kafka message after the context ended. offset: %v", msg.Offset))
}

// IsPermanent reports whether err means that the message itself was rejected,
// so that every retry would fail the same way. That is the case when it is
// larger than Producer.MaxMessageBytes (sarama returns a ConfigurationError)
// or than the broker's limit, when its record batch is too large, when the
// broker finds its topic or record invalid, when it violates a broker policy,
// or when the broker does not support its message format.
func IsPermanent(err error) bool {
	var configErr sarama.ConfigurationError
	return errors.As(err, &configErr) ||
		errors.Is(err, sarama.ErrMessageSizeTooLarge) ||
		errors.Is(err, sarama.ErrMessageSetSizeTooLarge) ||
		errors.Is(err, sarama.ErrInvalidTopic) ||
		errors.Is(err, sarama.ErrInvalidRecord) ||
		errors.Is(err, sarama.ErrPolicyViolation) ||
		errors.Is(err, sarama.ErrUnsupportedForMessageFormat)
}

// enqueueUnlessPermanent queues msg for retry, or drops it with a log line if
// err is permanent.
func (p *Producer) enqueueUnlessPermanent(msg *sarama.ProducerMessage, err error) {
	if IsPermanent(err) {
		p.logRejected(msg, err)
		return
	}
	p.enqueue(msg)
}

func (p *Producer) logRejected(msg *sarama.ProducerMessage, err error) {
	p.logger.ErrorContext(messageContext(msg), fmt.Sprintf("Kafka rejected the message, dropping it without retry: %v", err))
}

// RetryEnabled reports whether messages that could not be delivered are kept
// for retry, which is the case unless KAFKA_RETRY_QUEUE_SIZE is 0.
func (p *Producer) RetryEnabled() bool {
	return p.queueSize > 0
}

// dispatchResults is the only reader of Successes and Errors. It hands each
// result to the channel in the message's Metadata.
func (p *Producer) dispatchResults() {
	defer close(p.resultsDone)
	successes, errs := p.Successes(), p.Errors()
	for successes != nil || errs != nil {
		select {
		case msg, ok := <-successes:
			if !ok {
				successes = nil
				continue
			}
			p.deliverResult(msg, nil)
		case perr, ok := <-errs:
			if !ok {
				errs = nil
				continue
			}
			p.deliverResult(perr.Msg, perr.Err)
		}
	}
}

func (p *Producer) deliverResult(msg *sarama.ProducerMessage, err error) {
	if result, ok := msg.Metadata.(chan error); ok {
		result <- err
	} else if err != nil {
		p.logger.Error(fmt.Sprintf("Failed to write message: %v", err))
	}
}

func (p *Producer) enqueue(msg *sarama.ProducerMessage) {
	if !p.RetryEnabled() {
		p.logger.ErrorContext(messageContext(msg), "Kafka retry queue is disabled (KAFKA_RETRY_QUEUE_SIZE is 0), dropping the message")
		return
	}
	p.mu.Lock()
	p.queue = append(p.queue, msg)
	dropped := p.dropOverflow()
	p.mu.Unlock()
	p.logDropped(dropped)
	select {
	case p.wake <- struct{}{}:
	default:
	}
}

// enqueueBehind queues msg if earlier messages are queued or being resent, so
// that msg cannot overtake them. It reports whether msg was queued.
func (p *Producer) enqueueBehind(msg *sarama.ProducerMessage) bool {
	p.mu.Lock()
	if len(p.queue) == 0 && !p.resending {
		p.mu.Unlock()
		return false
	}
	p.queue = append(p.queue, msg)
	dropped := p.dropOverflow()
	p.mu.Unlock()
	p.logDropped(dropped)
	return true
}

// finishResend marks the resend of msg as done and, if requeue is set, puts
// msg back first in the queue.
func (p *Producer) finishResend(msg *sarama.ProducerMessage, requeue bool) {
	p.mu.Lock()
	p.resending = false
	var dropped []*sarama.ProducerMessage
	if requeue {
		p.queue = slices.Insert(p.queue, 0, msg)
		dropped = p.dropOverflow()
	}
	p.mu.Unlock()
	p.logDropped(dropped)
}

// dropOverflow must be called with p.mu held. It returns the dropped messages,
// which the caller logs with logDropped after releasing p.mu.
func (p *Producer) dropOverflow() []*sarama.ProducerMessage {
	var dropped []*sarama.ProducerMessage
	for len(p.queue) > p.queueSize {
		dropped = append(dropped, p.queue[0])
		p.queue[0] = nil
		p.queue = p.queue[1:]
	}
	return dropped
}

func (p *Producer) logDropped(dropped []*sarama.ProducerMessage) {
	for _, msg := range dropped {
		p.logger.ErrorContext(messageContext(msg), fmt.Sprintf("Kafka retry queue is full (%d messages), dropping the oldest message", p.queueSize))
	}
}

func (p *Producer) popFirst() *sarama.ProducerMessage {
	p.mu.Lock()
	defer p.mu.Unlock()
	if len(p.queue) == 0 || p.closed {
		return nil
	}
	msg := p.queue[0]
	p.queue[0] = nil
	p.queue = p.queue[1:]
	p.resending = true
	return msg
}

func (p *Producer) queued() int {
	p.mu.Lock()
	defer p.mu.Unlock()
	return len(p.queue)
}

// retryQueued resends the queue after each failure, waiting longer after each
// failed attempt. When Shutdown is called, it makes one last attempt at once
// and returns.
func (p *Producer) retryQueued() {
	defer close(p.retryDone)
	for {
		select {
		case <-p.wake:
		case <-p.stop:
			p.resendQueued()
			return
		}
		backoff := p.retryBackoff
		for {
			select {
			case <-time.After(backoff):
			case <-p.stop:
				p.resendQueued()
				return
			}
			if p.resendQueued() {
				break
			}
			backoff = min(2*backoff, maxRetryBackoff)
		}
	}
}

// Shutdown makes one last attempt to deliver the queued messages, logs how many
// are dropped, and closes the producer. It returns when ctx is done at the
// latest, and then leaves the producer open if the last attempt is still
// running. Send must not be called after Shutdown. SendUntracked may be called
// at any time.
func (p *Producer) Shutdown(ctx context.Context) {
	close(p.stop)
	select {
	case <-p.retryDone:
	case <-ctx.Done():
	}
	p.mu.Lock()
	p.closed = true
	dropped := len(p.queue)
	p.queue = nil
	p.mu.Unlock()
	if dropped > 0 {
		p.logger.Error(fmt.Sprintf("Shutting down with %d messages in the Kafka retry queue, dropping them", dropped))
	}
	select {
	case <-p.retryDone:
		// p.closed is set, so no SendUntracked call starts any more, and the
		// ones in progress return now that p.stop is closed. Wait for them, so
		// that none of them sends on the input that AsyncClose closes.
		p.untracked.Wait()
		p.AsyncClose()
		select {
		case <-p.resultsDone:
		case <-ctx.Done():
		}
	case <-ctx.Done():
	}
}

// resendQueued sends queued messages in order, one at a time, until the queue is
// empty (true) or a message fails and is put back first in the queue (false).
// A message that is rejected permanently is dropped instead.
func (p *Producer) resendQueued() bool {
	for {
		msg := p.popFirst()
		if msg == nil {
			return true
		}
		headers := msg.Headers
		ctx, span := startRetrySpan(msg)
		result := make(chan error, 1)
		msg.Metadata = result
		p.Input() <- msg
		err := <-result
		endRetrySpan(span, msg, err)
		if err != nil {
			// The next attempt is again a child of the span that published msg first.
			msg.Headers = headers
		}
		if IsPermanent(err) {
			p.finishResend(msg, false)
			p.logRejected(msg, err)
			continue
		}
		p.finishResend(msg, err != nil)
		if err != nil {
			p.logger.WarnContext(ctx, fmt.Sprintf("Retry of queued Kafka message failed, %d messages queued: %v", p.queued(), err))
			return false
		}
		p.logger.InfoContext(ctx, fmt.Sprintf("Delivered queued Kafka message on retry. offset: %v, %d messages still queued", msg.Offset, p.queued()))
	}
}

// startRetrySpan starts a producer span for one resend of msg, as a child of the
// span that published msg first, and puts its trace context into the message
// headers, so that the consumers' spans follow the attempt that delivered msg.
func startRetrySpan(msg *sarama.ProducerMessage) (context.Context, trace.Span) {
	ctx, span := otel.Tracer("checkout").Start(messageContext(msg), fmt.Sprintf("%s publish", msg.Topic),
		trace.WithSpanKind(trace.SpanKindProducer),
		trace.WithAttributes(
			semconv.PeerService("kafka"),
			semconv.NetworkTransportTCP,
			semconv.MessagingSystemKafka,
			semconv.MessagingDestinationName(msg.Topic),
			semconv.MessagingOperationPublish,
		),
	)
	carrier := propagation.MapCarrier{}
	otel.GetTextMapPropagator().Inject(ctx, carrier)
	headers := make([]sarama.RecordHeader, 0, len(msg.Headers))
	for _, h := range msg.Headers {
		if _, replaced := carrier[string(h.Key)]; !replaced {
			headers = append(headers, h)
		}
	}
	for key, value := range carrier {
		headers = append(headers, sarama.RecordHeader{Key: []byte(key), Value: []byte(value)})
	}
	msg.Headers = headers
	return ctx, span
}

func endRetrySpan(span trace.Span, msg *sarama.ProducerMessage, err error) {
	span.SetAttributes(attribute.Bool("messaging.kafka.producer.success", err == nil))
	if err != nil {
		span.SetStatus(codes.Error, err.Error())
	} else {
		span.SetAttributes(semconv.MessagingKafkaMessageOffset(int(msg.Offset)))
	}
	span.End()
}

// messageContext returns the trace context carried in the message headers, so
// that retry logs are correlated with the trace of the order.
func messageContext(msg *sarama.ProducerMessage) context.Context {
	carrier := propagation.MapCarrier{}
	for _, h := range msg.Headers {
		carrier[string(h.Key)] = string(h.Value)
	}
	return otel.GetTextMapPropagator().Extract(context.Background(), carrier)
}

// configureSecurity applies the optional KAFKA_SECURITY_PROTOCOL, KAFKA_SASL_MECHANISM,
// KAFKA_SASL_USERNAME and KAFKA_SASL_PASSWORD settings, so the producer can connect to a
// Kafka cluster that requires TLS and/or SASL. Without them the connection stays plaintext.
func configureSecurity(saramaConfig *sarama.Config) error {
	protocol := strings.ToUpper(os.Getenv("KAFKA_SECURITY_PROTOCOL"))
	switch protocol {
	case "", "PLAINTEXT":
		return nil
	case "SSL", "SASL_PLAINTEXT", "SASL_SSL":
	default:
		return fmt.Errorf("unsupported KAFKA_SECURITY_PROTOCOL %q", protocol)
	}

	if protocol == "SSL" || protocol == "SASL_SSL" {
		saramaConfig.Net.TLS.Enable = true
		saramaConfig.Net.TLS.Config = &tls.Config{MinVersion: tls.VersionTLS12}
	}

	if protocol == "SASL_PLAINTEXT" || protocol == "SASL_SSL" {
		saramaConfig.Net.SASL.Enable = true
		saramaConfig.Net.SASL.User = os.Getenv("KAFKA_SASL_USERNAME")
		saramaConfig.Net.SASL.Password = os.Getenv("KAFKA_SASL_PASSWORD")

		if saramaConfig.Net.SASL.User == "" {
			return fmt.Errorf("KAFKA_SASL_USERNAME is required when SASL is enabled")
		}
		if saramaConfig.Net.SASL.Password == "" {
			return fmt.Errorf("KAFKA_SASL_PASSWORD is required when SASL is enabled")
		}

		switch mechanism := strings.ToUpper(os.Getenv("KAFKA_SASL_MECHANISM")); mechanism {
		case "", "PLAIN":
			saramaConfig.Net.SASL.Mechanism = sarama.SASLTypePlaintext
		case "SCRAM-SHA-256":
			saramaConfig.Net.SASL.Mechanism = sarama.SASLTypeSCRAMSHA256
			saramaConfig.Net.SASL.SCRAMClientGeneratorFunc = func() sarama.SCRAMClient {
				return &scramClient{HashGeneratorFcn: scram.SHA256}
			}
		case "SCRAM-SHA-512":
			saramaConfig.Net.SASL.Mechanism = sarama.SASLTypeSCRAMSHA512
			saramaConfig.Net.SASL.SCRAMClientGeneratorFunc = func() sarama.SCRAMClient {
				return &scramClient{HashGeneratorFcn: scram.SHA512}
			}
		default:
			return fmt.Errorf("unsupported KAFKA_SASL_MECHANISM %q", mechanism)
		}
	}

	return nil
}

// scramClient implements sarama.SCRAMClient, which sarama needs for the SCRAM-SHA-* mechanisms.
// Based on https://github.com/IBM/sarama/blob/main/examples/sasl_scram_client/scram_client.go
type scramClient struct {
	*scram.Client
	*scram.ClientConversation
	scram.HashGeneratorFcn
}

func (x *scramClient) Begin(userName, password, authzID string) (err error) {
	x.Client, err = x.HashGeneratorFcn.NewClient(userName, password, authzID)
	if err != nil {
		return err
	}
	x.ClientConversation = x.Client.NewConversation()
	return nil
}

func (x *scramClient) Step(challenge string) (string, error) {
	return x.ClientConversation.Step(challenge)
}

func (x *scramClient) Done() bool {
	return x.ClientConversation.Done()
}
