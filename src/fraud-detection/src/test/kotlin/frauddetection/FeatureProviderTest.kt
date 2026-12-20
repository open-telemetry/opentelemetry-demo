/*
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */

package frauddetection

import dev.openfeature.contrib.providers.flagd.FlagdProvider
import dev.openfeature.contrib.providers.ofrep.OfrepProvider
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertInstanceOf
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.assertThrows
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.CsvSource
import org.junit.jupiter.params.provider.NullSource
import org.junit.jupiter.params.provider.ValueSource
import java.time.Duration

class FeatureProviderTest {

    @ParameterizedTest
    @NullSource
    @ValueSource(strings = ["", "grpc", "GRPC", " grpc "])
    fun usesFlagdGrpcProviderByDefault(protocol: String?) {
        assertInstanceOf(FlagdProvider::class.java, newProvider(protocol))
    }

    @ParameterizedTest
    @ValueSource(strings = ["ofrep", "OFREP", " ofrep "])
    fun usesOfrepProvider(protocol: String) {
        assertInstanceOf(OfrepProvider::class.java, newProvider(protocol))
    }

    @Test
    fun rejectsUnsupportedProtocol() {
        val error = assertThrows<IllegalArgumentException> { newProvider("bogus") }

        assertTrue(error.message!!.contains("unsupported FLAGD_PROTOCOL \"bogus\""))
    }

    @ParameterizedTest
    @CsvSource(
        nullValues = ["null"],
        value = [
            "https://flagd.example.com, flagd, 8016, https://flagd.example.com",
            "null,                      flagd, 9000, http://flagd:9000",
            "'',                        flagd, 9000, http://flagd:9000",
            "'  ',                      flagd, 9000, http://flagd:9000",
            "null,                      null,  null, http://localhost:8016",
            "null,                      '',    '',   http://localhost:8016",
        ]
    )
    fun resolvesOfrepBaseUrl(endpoint: String?, host: String?, port: String?, expected: String) {
        assertEquals(expected, ofrepOptions(endpoint, host, port).baseUrl)
    }

    @ParameterizedTest
    @CsvSource("not a url, 8016", "'', not-a-port")
    fun failsFastOnInvalidOfrepUrl(endpoint: String, port: String) {
        assertThrows<IllegalArgumentException> { newFeatureProvider("ofrep", endpoint, "flagd", port) }
    }

    @Test
    fun boundsOfrepRequestsToOneSecond() {
        val options = ofrepOptions(null, "flagd", "8016")

        assertEquals(Duration.ofSeconds(1), options.requestTimeout)
        assertEquals(Duration.ofSeconds(1), options.connectTimeout)
    }

    private fun newProvider(protocol: String?) = newFeatureProvider(protocol, null, "flagd", "8016")
}
