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
import org.springframework.util.StringUtils;

@Configuration(proxyBeanMethods = false)
class FeatureFlagConfiguration {

  private static final Duration OFREP_TIMEOUT = Duration.ofSeconds(1);

  @Bean
  FeatureProvider flagdProvider(
      OpenTelemetry openTelemetry,
      @Value("${FLAGD_PROTOCOL:grpc}") String protocol,
      @Value("${OFREP_ENDPOINT:}") String ofrepEndpoint) {
    return newFeatureProvider(openTelemetry, protocol, ofrepEndpoint);
  }

  @Bean
  Client featureFlagClient(FeatureProvider featureProvider) {
    OpenFeatureAPI api = OpenFeatureAPI.getInstance();
    api.setProvider(featureProvider);
    api.addHooks(new TracesHook());
    return api.getClient();
  }

  static FeatureProvider newFeatureProvider(
      OpenTelemetry openTelemetry, String protocol, String ofrepEndpoint) {
    String normalized = protocol == null ? "" : protocol.trim().toLowerCase(Locale.ROOT);
    switch (normalized) {
      case "":
      case "grpc":
        return new FlagdProvider(FlagdOptions.builder().openTelemetry(openTelemetry).build());
      case "ofrep":
        return OfrepProvider.constructProvider(ofrepOptions(ofrepEndpoint));
      default:
        throw new IllegalArgumentException(
            "unsupported FLAGD_PROTOCOL \"" + normalized + "\": expected \"grpc\" or \"ofrep\"");
    }
  }

  static OfrepProviderOptions ofrepOptions(String endpoint) {
    if (!StringUtils.hasText(endpoint)) {
      throw new IllegalArgumentException(
          "OFREP_ENDPOINT must be set when FLAGD_PROTOCOL is \"ofrep\"");
    }
    return OfrepProviderOptions.builder()
        // The OFREP provider appends `/ofrep/v1/...` to baseUrl, so drop any trailing slash
        .baseUrl(StringUtils.trimTrailingCharacter(endpoint.strip(), '/'))
        .requestTimeout(OFREP_TIMEOUT)
        .connectTimeout(OFREP_TIMEOUT)
        .build();
  }
}
