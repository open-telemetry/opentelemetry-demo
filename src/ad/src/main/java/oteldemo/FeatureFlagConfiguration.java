/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */

package oteldemo;

import dev.openfeature.contrib.providers.flagd.FlagdOptions;
import dev.openfeature.contrib.providers.flagd.FlagdProvider;
import dev.openfeature.contrib.providers.ofrep.OfrepProvider;
import dev.openfeature.contrib.providers.ofrep.OfrepProviderOptions;
import dev.openfeature.sdk.FeatureProvider;
import java.time.Duration;
import java.util.Locale;

final class FeatureFlagConfiguration {

  private static final Duration OFREP_TIMEOUT = Duration.ofSeconds(1);

  private FeatureFlagConfiguration() {}

  static FeatureProvider newFeatureProvider(
      String protocol, String ofrepEndpoint, String host, String ofrepPort) {
    String normalized = protocol == null ? "" : protocol.trim().toLowerCase(Locale.ROOT);
    switch (normalized) {
      case "":
      case "grpc":
        return new FlagdProvider(FlagdOptions.builder().withGlobalTelemetry(true).build());
      case "ofrep":
        return OfrepProvider.constructProvider(ofrepOptions(ofrepEndpoint, host, ofrepPort));
      default:
        throw new IllegalArgumentException(
            "unsupported FLAGD_PROTOCOL \"" + normalized + "\": expected \"grpc\" or \"ofrep\"");
    }
  }

  static OfrepProviderOptions ofrepOptions(String ofrepEndpoint, String host, String ofrepPort) {
    return OfrepProviderOptions.builder()
        .baseUrl(ofrepBaseUrl(ofrepEndpoint, host, ofrepPort))
        .requestTimeout(OFREP_TIMEOUT)
        .connectTimeout(OFREP_TIMEOUT)
        .build();
  }

  private static String ofrepBaseUrl(String ofrepEndpoint, String host, String ofrepPort) {
    if (!isBlank(ofrepEndpoint)) {
      return ofrepEndpoint;
    }
    return "http://"
        + (isBlank(host) ? "localhost" : host)
        + ":"
        + (isBlank(ofrepPort) ? "8016" : ofrepPort);
  }

  private static boolean isBlank(String value) {
    return value == null || value.isBlank();
  }
}
