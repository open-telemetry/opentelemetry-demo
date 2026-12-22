/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */

package oteldemo.recommendation;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.sun.net.httpserver.HttpServer;
import dev.openfeature.contrib.providers.flagd.FlagdProvider;
import dev.openfeature.contrib.providers.ofrep.OfrepProvider;
import dev.openfeature.contrib.providers.ofrep.OfrepProviderOptions;
import dev.openfeature.sdk.FeatureProvider;
import dev.openfeature.sdk.ImmutableContext;
import io.opentelemetry.api.OpenTelemetry;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.NullSource;
import org.junit.jupiter.params.provider.ValueSource;

class FeatureFlagConfigurationTests {

  @ParameterizedTest
  @NullSource
  @ValueSource(strings = {"", "grpc", "GRPC", " grpc "})
  void usesFlagdGrpcProviderByDefault(String protocol) {
    FeatureProvider provider = newProvider(protocol);

    assertThat(provider).isInstanceOf(FlagdProvider.class);
  }

  @ParameterizedTest
  @ValueSource(strings = {"ofrep", "OFREP", " ofrep "})
  void usesOfrepProvider(String protocol) {
    FeatureProvider provider = newProvider(protocol);

    assertThat(provider).isInstanceOf(OfrepProvider.class);
  }

  @Test
  void rejectsUnsupportedProtocol() {
    assertThatThrownBy(() -> newProvider("bogus"))
        .isInstanceOf(IllegalArgumentException.class)
        .hasMessageContaining("unsupported FLAGD_PROTOCOL \"bogus\"");
  }

  @ParameterizedTest
  @NullSource
  @ValueSource(strings = {"", " "})
  void requiresOfrepEndpointOnlyForOfrep(String endpoint) {
    assertThatThrownBy(() -> newProvider("ofrep", endpoint))
        .isInstanceOf(IllegalArgumentException.class)
        .hasMessage("OFREP_ENDPOINT must be set when FLAGD_PROTOCOL is \"ofrep\"");
    assertThat(newProvider("grpc", endpoint)).isInstanceOf(FlagdProvider.class);
  }

  @Test
  void failsFastOnInvalidOfrepEndpoint() {
    assertThatThrownBy(() -> newProvider("ofrep", "http://flagd:not-a-port"))
        .isInstanceOf(IllegalArgumentException.class);
  }

  @ParameterizedTest
  @CsvSource({
    "https://whatever:8016, https://whatever:8016",
    "http://flagd:8016/, http://flagd:8016",
    "http://flagd:8016//, http://flagd:8016",
    "https://flagd.example.com/flags/, https://flagd.example.com/flags",
  })
  void usesOfrepEndpointAsBaseUrl(String endpoint, String baseUrl) {
    OfrepProviderOptions options = FeatureFlagConfiguration.ofrepOptions(endpoint);

    assertThat(options.getBaseUrl()).isEqualTo(baseUrl);
  }

  @ParameterizedTest
  @CsvSource({
    "'', /ofrep/v1/evaluate/flags/testFlag",
    "/, /ofrep/v1/evaluate/flags/testFlag",
    "/flags, /flags/ofrep/v1/evaluate/flags/testFlag",
    "/flags/, /flags/ofrep/v1/evaluate/flags/testFlag",
  })
  void evaluatesFlagsThroughOfrepEndpoint(String suffix, String expectedPath) throws IOException {
    AtomicReference<String> requestedPath = new AtomicReference<>();
    HttpServer server = HttpServer.create(new InetSocketAddress("localhost", 0), 0);
    server.createContext(
        "/",
        exchange -> {
          requestedPath.set(exchange.getRequestURI().getPath());
          byte[] body =
              "{\"key\":\"testFlag\",\"value\":true,\"metadata\":{}}"
                  .getBytes(StandardCharsets.UTF_8);
          exchange.sendResponseHeaders(200, body.length);
          exchange.getResponseBody().write(body);
          exchange.close();
        });
    server.start();
    FeatureProvider provider =
        newProvider("ofrep", "http://localhost:" + server.getAddress().getPort() + suffix);
    try {
      assertThat(
              provider
                  .getBooleanEvaluation("testFlag", false, new ImmutableContext())
                  .getValue())
          .isTrue();
      assertThat(requestedPath).hasValue(expectedPath);
    } finally {
      provider.shutdown();
      server.stop(0);
    }
  }

  @Test
  void boundsOfrepRequestsToOneSecond() {
    OfrepProviderOptions options = FeatureFlagConfiguration.ofrepOptions("http://flagd:8016");

    assertThat(options.getRequestTimeout()).isEqualTo(Duration.ofSeconds(1));
    assertThat(options.getConnectTimeout()).isEqualTo(Duration.ofSeconds(1));
  }

  private static FeatureProvider newProvider(String protocol) {
    return newProvider(protocol, "http://flagd:8016");
  }

  private static FeatureProvider newProvider(String protocol, String ofrepEndpoint) {
    return FeatureFlagConfiguration.newFeatureProvider(
        OpenTelemetry.noop(), protocol, ofrepEndpoint);
  }
}
