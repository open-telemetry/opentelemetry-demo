/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */

package oteldemo.recommendation;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import dev.openfeature.contrib.providers.flagd.FlagdProvider;
import dev.openfeature.contrib.providers.ofrep.OfrepProvider;
import dev.openfeature.contrib.providers.ofrep.OfrepProviderOptions;
import dev.openfeature.sdk.FeatureProvider;
import io.opentelemetry.api.OpenTelemetry;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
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

  @Test
  void failsFastOnInvalidOfrepEndpoint() {
    assertThatThrownBy(
            () ->
                FeatureFlagConfiguration.newFeatureProvider(
                    OpenTelemetry.noop(), "ofrep", "flagd", "not-a-port"))
        .isInstanceOf(IllegalArgumentException.class);
  }

  @Test
  void buildsOfrepEndpointFromHostAndPort() {
    OfrepProviderOptions options = FeatureFlagConfiguration.ofrepOptions("flagd", "8016");

    assertThat(options.getBaseUrl()).isEqualTo("http://flagd:8016");
  }

  @Test
  void boundsOfrepRequestsToOneSecond() {
    OfrepProviderOptions options = FeatureFlagConfiguration.ofrepOptions("flagd", "8016");

    assertThat(options.getRequestTimeout()).isEqualTo(Duration.ofSeconds(1));
    assertThat(options.getConnectTimeout()).isEqualTo(Duration.ofSeconds(1));
  }

  private static FeatureProvider newProvider(String protocol) {
    return FeatureFlagConfiguration.newFeatureProvider(
        OpenTelemetry.noop(), protocol, "flagd", "8016");
  }
}
