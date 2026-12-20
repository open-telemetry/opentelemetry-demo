/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */

package oteldemo;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.openfeature.contrib.providers.flagd.FlagdProvider;
import dev.openfeature.contrib.providers.ofrep.OfrepProvider;
import dev.openfeature.contrib.providers.ofrep.OfrepProviderOptions;
import dev.openfeature.sdk.FeatureProvider;
import java.time.Duration;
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
    assertInstanceOf(FlagdProvider.class, newProvider(protocol));
  }

  @ParameterizedTest
  @ValueSource(strings = {"ofrep", "OFREP", " ofrep "})
  void usesOfrepProvider(String protocol) {
    assertInstanceOf(OfrepProvider.class, newProvider(protocol));
  }

  @Test
  void rejectsUnsupportedProtocol() {
    IllegalArgumentException error =
        assertThrows(IllegalArgumentException.class, () -> newProvider("bogus"));

    assertTrue(error.getMessage().contains("unsupported FLAGD_PROTOCOL \"bogus\""));
  }

  @ParameterizedTest
  @CsvSource(
      nullValues = "null",
      value = {
        "https://flagd.example.com, flagd, 8016, https://flagd.example.com",
        "null,                      flagd, 9000, http://flagd:9000",
        "'',                        flagd, 9000, http://flagd:9000",
        "'  ',                      flagd, 9000, http://flagd:9000",
        "null,                      null,  null, http://localhost:8016",
        "null,                      '',    '',   http://localhost:8016"
      })
  void resolvesOfrepBaseUrl(String endpoint, String host, String port, String expected) {
    OfrepProviderOptions options = FeatureFlagConfiguration.ofrepOptions(endpoint, host, port);

    assertEquals(expected, options.getBaseUrl());
  }

  @ParameterizedTest
  @CsvSource({"not a url, 8016", "'', not-a-port"})
  void failsFastOnInvalidOfrepUrl(String endpoint, String port) {
    assertThrows(
        IllegalArgumentException.class,
        () -> FeatureFlagConfiguration.newFeatureProvider("ofrep", endpoint, "flagd", port));
  }

  @Test
  void boundsOfrepRequestsToOneSecond() {
    OfrepProviderOptions options = FeatureFlagConfiguration.ofrepOptions(null, "flagd", "8016");

    assertEquals(Duration.ofSeconds(1), options.getRequestTimeout());
    assertEquals(Duration.ofSeconds(1), options.getConnectTimeout());
  }

  private static FeatureProvider newProvider(String protocol) {
    return FeatureFlagConfiguration.newFeatureProvider(protocol, null, "flagd", "8016");
  }
}
