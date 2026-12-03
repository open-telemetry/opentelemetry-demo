// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

using Confluent.Kafka;
using Xunit;

namespace Accounting.Tests;

public class ConsumerTests
{
    private static ConsumerConfig BuildConfig(
        string? securityProtocol = null,
        string? saslMechanism = null,
        string? saslUsername = null,
        string? saslPassword = null,
        string? sslCaLocation = null)
        => Consumer.BuildConfig("localhost:9092", securityProtocol, saslMechanism, saslUsername, saslPassword, sslCaLocation);

    [Fact]
    public void BuildConfig_NoSecurity_UsesPlaintext()
    {
        var conf = BuildConfig();

        Assert.Equal("accounting", conf.GroupId);
        Assert.Equal("localhost:9092", conf.BootstrapServers);
        Assert.Null(conf.Get("security.protocol"));
    }

    [Fact]
    public void BuildConfig_SSL_SetsSecurityProtocol()
    {
        var conf = BuildConfig(securityProtocol: "SSL");

        Assert.Equal("SSL", conf.Get("security.protocol"));
    }

    [Fact]
    public void BuildConfig_Plaintext_SetsSecurityProtocol()
    {
        var conf = BuildConfig(securityProtocol: "PLAINTEXT");

        Assert.Equal("PLAINTEXT", conf.Get("security.protocol"));
    }

    [Fact]
    public void BuildConfig_SASLPlaintext_SetsCredentials()
    {
        var conf = BuildConfig(
            securityProtocol: "SASL_PLAINTEXT",
            saslMechanism: "PLAIN",
            saslUsername: "testuser",
            saslPassword: "testpass");

        Assert.Equal("SASL_PLAINTEXT", conf.Get("security.protocol"));
        Assert.Equal("PLAIN", conf.Get("sasl.mechanism"));
        Assert.Equal("testuser", conf.SaslUsername);
        Assert.Equal("testpass", conf.SaslPassword);
    }

    [Fact]
    public void BuildConfig_SASLSSL_SetsCredentials()
    {
        var conf = BuildConfig(
            securityProtocol: "SASL_SSL",
            saslUsername: "testuser",
            saslPassword: "testpass");

        Assert.Equal("SASL_SSL", conf.Get("security.protocol"));
        Assert.Equal("PLAIN", conf.Get("sasl.mechanism"));
        Assert.Equal("testuser", conf.SaslUsername);
        Assert.Equal("testpass", conf.SaslPassword);
    }

    [Fact]
    public void BuildConfig_SASLSSL_SCRAMSHA256()
    {
        var conf = BuildConfig(
            securityProtocol: "SASL_SSL",
            saslMechanism: "SCRAM-SHA-256",
            saslUsername: "testuser",
            saslPassword: "testpass");

        Assert.Equal("SCRAM-SHA-256", conf.Get("sasl.mechanism"));
    }

    [Fact]
    public void BuildConfig_SASLSSL_SCRAMSHA512()
    {
        var conf = BuildConfig(
            securityProtocol: "SASL_SSL",
            saslMechanism: "SCRAM-SHA-512",
            saslUsername: "testuser",
            saslPassword: "testpass");

        Assert.Equal("SCRAM-SHA-512", conf.Get("sasl.mechanism"));
    }

    [Fact]
    public void BuildConfig_NormalizesProtocolAndMechanism()
    {
        var conf = BuildConfig(
            securityProtocol: "sasl_ssl",
            saslMechanism: "scram-sha-256",
            saslUsername: "testuser",
            saslPassword: "testpass");

        Assert.Equal("SASL_SSL", conf.Get("security.protocol"));
        Assert.Equal("SCRAM-SHA-256", conf.Get("sasl.mechanism"));
    }

    [Fact]
    public void BuildConfig_InvalidProtocol_Throws()
    {
        var exception = Assert.Throws<InvalidOperationException>(
            () => BuildConfig(securityProtocol: "INVALID"));

        Assert.Contains("Unsupported KAFKA_SECURITY_PROTOCOL", exception.Message);
        Assert.Contains("INVALID", exception.Message);
    }

    [Fact]
    public void BuildConfig_InvalidMechanism_Throws()
    {
        var exception = Assert.Throws<InvalidOperationException>(
            () => BuildConfig(
                securityProtocol: "SASL_SSL",
                saslMechanism: "GSSAPI",
                saslUsername: "testuser",
                saslPassword: "testpass"));

        Assert.Contains("Unsupported KAFKA_SASL_MECHANISM", exception.Message);
        Assert.Contains("GSSAPI", exception.Message);
    }

    [Fact]
    public void BuildConfig_MissingUsername_Throws()
    {
        var exception = Assert.Throws<InvalidOperationException>(
            () => BuildConfig(
                securityProtocol: "SASL_SSL",
                saslMechanism: "PLAIN",
                saslPassword: "testpass"));

        Assert.Contains("KAFKA_SASL_USERNAME is required", exception.Message);
    }

    [Fact]
    public void BuildConfig_MissingPassword_Throws()
    {
        var exception = Assert.Throws<InvalidOperationException>(
            () => BuildConfig(
                securityProtocol: "SASL_SSL",
                saslMechanism: "PLAIN",
                saslUsername: "testuser"));

        Assert.Contains("KAFKA_SASL_PASSWORD is required", exception.Message);
    }

    [Fact]
    public void BuildConfig_SaslCredentialsWithoutProtocol_Throws()
    {
        var exception = Assert.Throws<InvalidOperationException>(
            () => BuildConfig(saslUsername: "testuser", saslPassword: "testpass"));

        Assert.Contains("KAFKA_SECURITY_PROTOCOL", exception.Message);
        Assert.Contains("SASL_PLAINTEXT", exception.Message);
        Assert.Contains("SASL_SSL", exception.Message);
    }

    [Fact]
    public void BuildConfig_SaslMechanismWithoutProtocol_Throws()
    {
        var exception = Assert.Throws<InvalidOperationException>(
            () => BuildConfig(saslMechanism: "PLAIN"));

        Assert.Contains("KAFKA_SECURITY_PROTOCOL", exception.Message);
    }

    [Fact]
    public void BuildConfig_SaslCredentialsWithSsl_Throws()
    {
        var exception = Assert.Throws<InvalidOperationException>(
            () => BuildConfig(
                securityProtocol: "SSL",
                saslUsername: "testuser",
                saslPassword: "testpass"));

        Assert.Contains("SASL_PLAINTEXT", exception.Message);
        Assert.Contains("SASL_SSL", exception.Message);
    }

    [Fact]
    public void BuildConfig_SaslCredentialsWithPlaintext_Throws()
    {
        var exception = Assert.Throws<InvalidOperationException>(
            () => BuildConfig(
                securityProtocol: "PLAINTEXT",
                saslUsername: "testuser",
                saslPassword: "testpass"));

        Assert.Contains("SASL_PLAINTEXT", exception.Message);
        Assert.Contains("SASL_SSL", exception.Message);
    }

    [Fact]
    public void BuildConfig_SaslPlaintext_Valid()
    {
        var conf = BuildConfig(
            securityProtocol: "SASL_PLAINTEXT",
            saslMechanism: "PLAIN",
            saslUsername: "testuser",
            saslPassword: "testpass");

        Assert.Equal("SASL_PLAINTEXT", conf.Get("security.protocol"));
        Assert.Equal("testuser", conf.SaslUsername);
        Assert.Equal("testpass", conf.SaslPassword);
    }

    [Fact]
    public void BuildConfig_SslCaLocation_Set()
    {
        var conf = BuildConfig(
            securityProtocol: "SASL_SSL",
            saslUsername: "testuser",
            saslPassword: "testpass",
            sslCaLocation: "/etc/ssl/certs/ca-bundle.crt");

        Assert.Equal("/etc/ssl/certs/ca-bundle.crt", conf.SslCaLocation);
    }

    [Fact]
    public void BuildConfig_SslCaLocation_UnsetByDefault()
    {
        var conf = BuildConfig(securityProtocol: "SSL");

        Assert.Null(conf.SslCaLocation);
    }
}
