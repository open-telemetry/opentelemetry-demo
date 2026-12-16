# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

require "ostruct"
require "pony"
require "sinatra"
require "open_feature/sdk"
require "openfeature/flagd/provider"
require "openfeature/ofrep/provider"

require "opentelemetry/sdk"
require "opentelemetry-logs-sdk"
require "opentelemetry-metrics-sdk"
require "opentelemetry/exporter/otlp"
require "opentelemetry-exporter-otlp-logs"
require "opentelemetry-exporter-otlp-metrics"
require "opentelemetry/instrumentation/sinatra"

set :port, ENV["EMAIL_PORT"]

# Initialize OpenFeature SDK with a flagd (gRPC) or OFREP provider
def build_feature_flag_provider
  protocol = ENV.fetch("FLAGD_PROTOCOL", "").strip.downcase
  host = ENV.fetch("FLAGD_HOST", "localhost")

  case protocol
  when "", "grpc"
    flagd_client = OpenFeature::Flagd::Provider.build_client
    flagd_client.configure do |config|
      config.host = host
      config.port = ENV.fetch("FLAGD_PORT", 8013).to_i
      config.tls = ENV.fetch("FLAGD_TLS", "false") == "true"
    end
    flagd_client
  when "ofrep"
    endpoint = ENV.fetch("OFREP_ENDPOINT", "")
    raise ArgumentError, "OFREP_ENDPOINT must be set when FLAGD_PROTOCOL is \"ofrep\"" if endpoint.empty?
    OpenFeature::OFREP::Provider.new(
      configuration: OpenFeature::OFREP::Configuration.new(base_url: endpoint)
    )
  else
    raise ArgumentError, "unsupported FLAGD_PROTOCOL #{protocol.inspect}: expected \"grpc\" or \"ofrep\""
  end
end

OpenFeature::SDK.configure do |config|
  config.set_provider(build_feature_flag_provider)
end

OpenTelemetry::SDK.configure do |c|
  c.use "OpenTelemetry::Instrumentation::Sinatra"
end

$logger = OpenTelemetry.logger_provider.logger(name: 'email')

otlp_metric_exporter = OpenTelemetry::Exporter::OTLP::Metrics::MetricsExporter.new
OpenTelemetry.meter_provider.add_metric_reader(otlp_metric_exporter)
meter = OpenTelemetry.meter_provider.meter("email")
$confirmation_counter = meter.create_counter("demo.notification.confirmations", unit: "1", description: "Counts the number of order confirmation emails sent")

post "/send_order_confirmation" do
  data = JSON.parse(request.body.read, object_class: OpenStruct)

  # get the current auto-instrumented span
  current_span = OpenTelemetry::Trace.current_span
  current_span.add_attributes({
    "demo.order.id" => data.order.order_id,
  })

  $confirmation_counter.add(1)
  send_email(data)

end

error do
  OpenTelemetry::Trace.current_span.record_exception(env['sinatra.error'])
end

def send_email(data)
  # create and start a manual span
  tracer = OpenTelemetry.tracer_provider.tracer('email')
  tracer.in_span("send_email") do |span|
    # Check if memory leak flag is enabled
    client = OpenFeature::SDK.build_client
    # The OFREP provider requires a targeting key; the order ID identifies this evaluation
    evaluation_context = OpenFeature::SDK::EvaluationContext.new(targeting_key: data.order.order_id)
    memory_leak_multiplier = client.fetch_integer_value(flag_key: "emailMemoryLeak", default_value: 0, evaluation_context: evaluation_context)

    # To speed up the memory leak we create a long email body
    confirmation_content = erb(:confirmation, locals: { order: data.order })
    whitespace_length = [0, confirmation_content.length * (memory_leak_multiplier-1)].max

    Pony.mail(
      to:       data.email,
      from:     "noreply@example.com",
      subject:  "Your confirmation email",
      body:     confirmation_content + " " * whitespace_length,
      via:      :test
    )

    # If not clearing the deliveries, the emails will accumulate in the test mailer
    # We use this to create a memory leak.
    if memory_leak_multiplier < 1
      Mail::TestMailer.deliveries.clear
    end

    span.set_attribute("demo.order.id", data.order.order_id)
    $logger.on_emit(
      timestamp: Time.now,
      severity_text: 'INFO',
      body: 'Order confirmation email sent',
      attributes: { 'demo.order.id' => data.order.order_id },
      event_name: 'email.confirmation_sent',
    )

    puts "Order confirmation email sent for order #{data.order.order_id}"
  end
  # manually created spans need to be ended
  # in Ruby, the method `in_span` ends it automatically
  # check out the OpenTelemetry Ruby docs at: 
  # https://opentelemetry.io/docs/instrumentation/ruby/manual/#creating-new-spans 
end
