/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */

package oteldemo.recommendation;

import dev.openfeature.contrib.hooks.otel.TracesHook;
import dev.openfeature.contrib.providers.flagd.FlagdOptions;
import dev.openfeature.contrib.providers.flagd.FlagdProvider;
import dev.openfeature.contrib.providers.ofrep.OfrepProvider;
import dev.openfeature.contrib.providers.ofrep.OfrepProviderOptions;
import dev.openfeature.sdk.Client;
import dev.openfeature.sdk.FeatureProvider;
import dev.openfeature.sdk.OpenFeatureAPI;
import io.opentelemetry.api.OpenTelemetry;
import java.time.Duration;
import java.util.Locale;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class FeatureFlagConfiguration {

  private static final Duration OFREP_TIMEOUT = Duration.ofSeconds(1);

  @Bean
  FeatureProvider flagdProvider(
      OpenTelemetry openTelemetry,
      @Value("${FLAGD_PROTOCOL:grpc}") String protocol,
      @Value("${FLAGD_HOST:localhost}") String host,
      @Value("${FLAGD_OFREP_PORT:8016}") String ofrepPort) {
    return newFeatureProvider(openTelemetry, protocol, host, ofrepPort);
  }

  @Bean
  Client featureFlagClient(FeatureProvider featureProvider) {
    OpenFeatureAPI api = OpenFeatureAPI.getInstance();
    api.setProvider(featureProvider);
    api.addHooks(new TracesHook());
    return api.getClient();
  }

  static FeatureProvider newFeatureProvider(
      OpenTelemetry openTelemetry, String protocol, String host, String ofrepPort) {
    String normalized = protocol == null ? "" : protocol.trim().toLowerCase(Locale.ROOT);
    switch (normalized) {
      case "":
      case "grpc":
        return new FlagdProvider(FlagdOptions.builder().openTelemetry(openTelemetry).build());
      case "ofrep":
        return OfrepProvider.constructProvider(ofrepOptions(host, ofrepPort));
      default:
        throw new IllegalArgumentException(
            "unsupported FLAGD_PROTOCOL \"" + normalized + "\": expected \"grpc\" or \"ofrep\"");
    }
  }

  static OfrepProviderOptions ofrepOptions(String host, String ofrepPort) {
    return OfrepProviderOptions.builder()
        .baseUrl("http://" + host + ":" + ofrepPort)
        .requestTimeout(OFREP_TIMEOUT)
        .connectTimeout(OFREP_TIMEOUT)
        .build();
  }
}
