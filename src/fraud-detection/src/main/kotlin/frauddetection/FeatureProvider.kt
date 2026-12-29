/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */

package frauddetection

import dev.openfeature.contrib.providers.flagd.FlagdOptions
import dev.openfeature.contrib.providers.flagd.FlagdProvider
import dev.openfeature.contrib.providers.ofrep.OfrepProvider
import dev.openfeature.contrib.providers.ofrep.OfrepProviderOptions
import dev.openfeature.sdk.FeatureProvider
import java.time.Duration
import java.util.Locale

private val ofrepTimeout: Duration = Duration.ofSeconds(1)

fun newFeatureProvider(
    protocol: String?,
    ofrepEndpoint: String?,
    host: String?,
    ofrepPort: String?
): FeatureProvider {
    return when (val normalized = protocol.orEmpty().trim().lowercase(Locale.ROOT)) {
        "", "grpc" -> FlagdProvider(FlagdOptions.builder().withGlobalTelemetry(true).build())
        "ofrep" -> OfrepProvider.constructProvider(ofrepOptions(ofrepEndpoint, host, ofrepPort))
        else -> throw IllegalArgumentException(
            "unsupported FLAGD_PROTOCOL \"$normalized\": expected \"grpc\" or \"ofrep\""
        )
    }
}

fun ofrepOptions(ofrepEndpoint: String?, host: String?, ofrepPort: String?): OfrepProviderOptions {
    val baseUrl = ofrepEndpoint?.takeUnless { it.isBlank() }
        ?: "http://${host.orDefault("localhost")}:${ofrepPort.orDefault("8016")}"

    return OfrepProviderOptions.builder()
        .baseUrl(baseUrl)
        .requestTimeout(ofrepTimeout)
        .connectTimeout(ofrepTimeout)
        .build()
}

private fun String?.orDefault(default: String): String = if (isNullOrBlank()) default else this
