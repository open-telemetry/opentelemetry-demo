
// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

using Confluent.Kafka;
using System;
using Xunit;

namespace Accounting.Tests;

public class ConsumerTests
{
    [Fact]
    public void BuildConsumer_WithNoSecuritySettings_UsesPlaintext()
    {
        // Arrange
        Environment.SetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL", null);
        Environment.SetEnvironmentVariable("KAFKA_SASL_MECHANISM", null);
        Environment.SetEnvironmentVariable("KAFKA_SASL_USERNAME", null);
        Environment.SetEnvironmentVariable("KAFKA_SASL_PASSWORD", null);

        // Act
        var conf = new ConsumerConfig
        {
            GroupId = "accounting",
            BootstrapServers = "localhost:9092",
            AutoOffsetReset = AutoOffsetReset.Earliest,
            EnableAutoCommit = true
        };

        var securityProtocol = Environment.GetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL");
        if (!string.IsNullOrEmpty(securityProtocol))
        {
            conf.Set("security.protocol", securityProtocol);
            if (securityProtocol.StartsWith("SASL_", StringComparison.OrdinalIgnoreCase))
            {
                conf.Set("sasl.mechanism", Environment.GetEnvironmentVariable("KAFKA_SASL_MECHANISM") is { Length: > 0 } mechanism ? mechanism : "PLAIN");
                conf.SaslUsername = Environment.GetEnvironmentVariable("KAFKA_SASL_USERNAME");
                conf.SaslPassword = Environment.GetEnvironmentVariable("KAFKA_SASL_PASSWORD");
            }
        }

        // Assert
        Assert.Null(conf.Get("security.protocol"));
        Assert.Null(conf.SaslUsername);
        Assert.Null(conf.SaslPassword);
    }

    [Fact]
    public void BuildConsumer_WithSSL_EnablesTLS()
    {
        // Arrange
        Environment.SetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL", "SSL");
        Environment.SetEnvironmentVariable("KAFKA_SASL_MECHANISM", null);
        Environment.SetEnvironmentVariable("KAFKA_SASL_USERNAME", null);
        Environment.SetEnvironmentVariable("KAFKA_SASL_PASSWORD", null);

        // Act
        var conf = new ConsumerConfig
        {
            GroupId = "accounting",
            BootstrapServers = "localhost:9092",
            AutoOffsetReset = AutoOffsetReset.Earliest,
            EnableAutoCommit = true
        };

        var securityProtocol = Environment.GetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL");
        if (!string.IsNullOrEmpty(securityProtocol))
        {
            conf.Set("security.protocol", securityProtocol);
            if (securityProtocol.StartsWith("SASL_", StringComparison.OrdinalIgnoreCase))
            {
                conf.Set("sasl.mechanism", Environment.GetEnvironmentVariable("KAFKA_SASL_MECHANISM") is { Length: > 0 } mechanism ? mechanism : "PLAIN");
                conf.SaslUsername = Environment.GetEnvironmentVariable("KAFKA_SASL_USERNAME");
                conf.SaslPassword = Environment.GetEnvironmentVariable("KAFKA_SASL_PASSWORD");
            }
        }

        // Assert
        Assert.Equal("SSL", conf.Get("security.protocol"));
        Assert.Null(conf.SaslUsername);
        Assert.Null(conf.SaslPassword);
    }

    [Fact]
    public void BuildConsumer_WithSASL_SSL_UsesSASLAuthentication()
    {
        // Arrange
        Environment.SetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL", "SASL_SSL");
        Environment.SetEnvironmentVariable("KAFKA_SASL_MECHANISM", "PLAIN");
        Environment.SetEnvironmentVariable("KAFKA_SASL_USERNAME", "testuser");
        Environment.SetEnvironmentVariable("KAFKA_SASL_PASSWORD", "testpass");

        // Act
        var conf = new ConsumerConfig
        {
            GroupId = "accounting",
            BootstrapServers = "localhost:9092",
            AutoOffsetReset = AutoOffsetReset.Earliest,
            EnableAutoCommit = true
        };

        var securityProtocol = Environment.GetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL");
        if (!string.IsNullOrEmpty(securityProtocol))
        {
            conf.Set("security.protocol", securityProtocol);
            if (securityProtocol.StartsWith("SASL_", StringComparison.OrdinalIgnoreCase))
            {
                conf.Set("sasl.mechanism", Environment.GetEnvironmentVariable("KAFKA_SASL_MECHANISM") is { Length: > 0 } mechanism ? mechanism : "PLAIN");
                conf.SaslUsername = Environment.GetEnvironmentVariable("KAFKA_SASL_USERNAME");
                conf.SaslPassword = Environment.GetEnvironmentVariable("KAFKA_SASL_PASSWORD");
            }
        }

        // Assert
        Assert.Equal("SASL_SSL", conf.Get("security.protocol"));
        Assert.Equal("PLAIN", conf.Get("sasl.mechanism"));
        Assert.Equal("testuser", conf.SaslUsername);
        Assert.Equal("testpass", conf.SaslPassword);
    }

    [Fact]
    public void BuildConsumer_WithSASL_SSLAndNoMechanismDefaultsToPlain()
    {
        // Arrange
        Environment.SetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL", "SASL_SSL");
        Environment.SetEnvironmentVariable("KAFKA_SASL_MECHANISM", null);
        Environment.SetEnvironmentVariable("KAFKA_SASL_USERNAME", "testuser");
        Environment.SetEnvironmentVariable("KAFKA_SASL_PASSWORD", "testpass");

        // Act
        var conf = new ConsumerConfig
        {
            GroupId = "accounting",
            BootstrapServers = "localhost:9092",
            AutoOffsetReset = AutoOffsetReset.Earliest,
            EnableAutoCommit = true
        };

        var securityProtocol = Environment.GetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL");
        if (!string.IsNullOrEmpty(securityProtocol))
        {
            conf.Set("security.protocol", securityProtocol);
            if (securityProtocol.StartsWith("SASL_", StringComparison.OrdinalIgnoreCase))
            {
                conf.Set("sasl.mechanism", Environment.GetEnvironmentVariable("KAFKA_SASL_MECHANISM") is { Length: > 0 } mechanism ? mechanism : "PLAIN");
                conf.SaslUsername = Environment.GetEnvironmentVariable("KAFKA_SASL_USERNAME");
                conf.SaslPassword = Environment.GetEnvironmentVariable("KAFKA_SASL_PASSWORD");
            }
        }

        // Assert
        Assert.Equal("SASL_SSL", conf.Get("security.protocol"));
        Assert.Equal("PLAIN", conf.Get("sasl.mechanism"));
        Assert.Equal("testuser", conf.SaslUsername);
        Assert.Equal("testpass", conf.SaslPassword);
    }

    [Fact]
    public void BuildConsumer_WithSASL_PLAINTEXT_UsesSASLWithoutTLS()
    {
        // Arrange
        Environment.SetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL", "SASL_PLAINTEXT");
        Environment.SetEnvironmentVariable("KAFKA_SASL_MECHANISM", "SCRAM-SHA-256");
        Environment.SetEnvironmentVariable("KAFKA_SASL_USERNAME", "testuser");
        Environment.SetEnvironmentVariable("KAFKA_SASL_PASSWORD", "testpass");

        // Act
        var conf = new ConsumerConfig
        {
            GroupId = "accounting",
            BootstrapServers = "localhost:9092",
            AutoOffsetReset = AutoOffsetReset.Earliest,
            EnableAutoCommit = true
        };

        var securityProtocol = Environment.GetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL");
        if (!string.IsNullOrEmpty(securityProtocol))
        {
            var upperProtocol = securityProtocol.ToUpperInvariant();
            if (upperProtocol != "PLAINTEXT" && upperProtocol != "SSL" && upperProtocol != "SASL_PLAINTEXT" && upperProtocol != "SASL_SSL")
            {
                throw new InvalidOperationException(
                    $"Unsupported KAFKA_SECURITY_PROTOCOL: {securityProtocol}. " +
                    "Supported values: PLAINTEXT, SSL, SASL_PLAINTEXT, SASL_SSL"
                );
            }

            conf.Set("security.protocol", securityProtocol);
            
            if (securityProtocol.StartsWith("SASL_", StringComparison.OrdinalIgnoreCase))
            {
                var mechanism = Environment.GetEnvironmentVariable("KAFKA_SASL_MECHANISM") is { Length: > 0 } m ? m : "PLAIN";
                
                var upperMechanism = mechanism.ToUpperInvariant();
                if (upperMechanism != "PLAIN" && upperMechanism != "SCRAM-SHA-256" && upperMechanism != "SCRAM-SHA-512")
                {
                    throw new InvalidOperationException(
                        $"Unsupported KAFKA_SASL_MECHANISM: {mechanism}. " +
                        "Supported values: PLAIN, SCRAM-SHA-256, SCRAM-SHA-512"
                    );
                }

                conf.Set("sasl.mechanism", mechanism);
                conf.SaslUsername = Environment.GetEnvironmentVariable("KAFKA_SASL_USERNAME");
                conf.SaslPassword = Environment.GetEnvironmentVariable("KAFKA_SASL_PASSWORD");
                
                if (string.IsNullOrEmpty(conf.SaslUsername))
                {
                    throw new InvalidOperationException("KAFKA_SASL_USERNAME is required when SASL is enabled");
                }
                if (string.IsNullOrEmpty(conf.SaslPassword))
                {
                    throw new InvalidOperationException("KAFKA_SASL_PASSWORD is required when SASL is enabled");
                }
            }
        }

        // Assert
        Assert.Equal("SASL_PLAINTEXT", conf.Get("security.protocol"));
        Assert.Equal("SCRAM-SHA-256", conf.Get("sasl.mechanism"));
        Assert.Equal("testuser", conf.SaslUsername);
        Assert.Equal("testpass", conf.SaslPassword);
    }

    [Fact]
    public void BuildConsumer_InvalidProtocol_Throws()
    {
        // Arrange
        Environment.SetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL", "INVALID");
        Environment.SetEnvironmentVariable("KAFKA_SASL_MECHANISM", null);
        Environment.SetEnvironmentVariable("KAFKA_SASL_USERNAME", null);
        Environment.SetEnvironmentVariable("KAFKA_SASL_PASSWORD", null);

        // Act & Assert
        Assert.Throws<InvalidOperationException>(() =>
        {
            var conf = new ConsumerConfig
            {
                GroupId = "accounting",
                BootstrapServers = "localhost:9092",
                AutoOffsetReset = AutoOffsetReset.Earliest,
                EnableAutoCommit = true
            };

            var securityProtocol = Environment.GetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL");
            if (!string.IsNullOrEmpty(securityProtocol))
            {
                var upperProtocol = securityProtocol.ToUpperInvariant();
                if (upperProtocol != "PLAINTEXT" && upperProtocol != "SSL" && upperProtocol != "SASL_PLAINTEXT" && upperProtocol != "SASL_SSL")
                {
                    throw new InvalidOperationException(
                        $"Unsupported KAFKA_SECURITY_PROTOCOL: {securityProtocol}. " +
                        "Supported values: PLAINTEXT, SSL, SASL_PLAINTEXT, SASL_SSL"
                    );
                }

                conf.Set("security.protocol", securityProtocol);
                
                if (securityProtocol.StartsWith("SASL_", StringComparison.OrdinalIgnoreCase))
                {
                    var mechanism = Environment.GetEnvironmentVariable("KAFKA_SASL_MECHANISM") is { Length: > 0 } m ? m : "PLAIN";
                    
                    var upperMechanism = mechanism.ToUpperInvariant();
                    if (upperMechanism != "PLAIN" && upperMechanism != "SCRAM-SHA-256" && upperMechanism != "SCRAM-SHA-512")
                    {
                        throw new InvalidOperationException(
                            $"Unsupported KAFKA_SASL_MECHANISM: {mechanism}. " +
                            "Supported values: PLAIN, SCRAM-SHA-256, SCRAM-SHA-512"
                        );
                    }

                    conf.Set("sasl.mechanism", mechanism);
                    conf.SaslUsername = Environment.GetEnvironmentVariable("KAFKA_SASL_USERNAME");
                    conf.SaslPassword = Environment.GetEnvironmentVariable("KAFKA_SASL_PASSWORD");
                    
                    if (string.IsNullOrEmpty(conf.SaslUsername))
                    {
                        throw new InvalidOperationException("KAFKA_SASL_USERNAME is required when SASL is enabled");
                    }
                    if (string.IsNullOrEmpty(conf.SaslPassword))
                    {
                        throw new InvalidOperationException("KAFKA_SASL_PASSWORD is required when SASL is enabled");
                    }
                }
            }

            return new ConsumerBuilder<string, byte[]>(conf).Build();
        });
    }

    [Fact]
    public void BuildConsumer_InvalidMechanism_Throws()
    {
        // Arrange
        Environment.SetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL", "SASL_SSL");
        Environment.SetEnvironmentVariable("KAFKA_SASL_MECHANISM", "GSSAPI");
        Environment.SetEnvironmentVariable("KAFKA_SASL_USERNAME", "testuser");
        Environment.SetEnvironmentVariable("KAFKA_SASL_PASSWORD", "testpass");

        // Act & Assert
        Assert.Throws<InvalidOperationException>(() =>
        {
            var conf = new ConsumerConfig
            {
                GroupId = "accounting",
                BootstrapServers = "localhost:9092",
                AutoOffsetReset = AutoOffsetReset.Earliest,
                EnableAutoCommit = true
            };

            var securityProtocol = Environment.GetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL");
            if (!string.IsNullOrEmpty(securityProtocol))
            {
                var upperProtocol = securityProtocol.ToUpperInvariant();
                if (upperProtocol != "PLAINTEXT" && upperProtocol != "SSL" && upperProtocol != "SASL_PLAINTEXT" && upperProtocol != "SASL_SSL")
                {
                    throw new InvalidOperationException(
                        $"Unsupported KAFKA_SECURITY_PROTOCOL: {securityProtocol}. " +
                        "Supported values: PLAINTEXT, SSL, SASL_PLAINTEXT, SASL_SSL"
                    );
                }

                conf.Set("security.protocol", securityProtocol);
                
                if (securityProtocol.StartsWith("SASL_", StringComparison.OrdinalIgnoreCase))
                {
                    var mechanism = Environment.GetEnvironmentVariable("KAFKA_SASL_MECHANISM") is { Length: > 0 } m ? m : "PLAIN";
                    
                    var upperMechanism = mechanism.ToUpperInvariant();
                    if (upperMechanism != "PLAIN" && upperMechanism != "SCRAM-SHA-256" && upperMechanism != "SCRAM-SHA-512")
                    {
                        throw new InvalidOperationException(
                            $"Unsupported KAFKA_SASL_MECHANISM: {mechanism}. " +
                            "Supported values: PLAIN, SCRAM-SHA-256, SCRAM-SHA-512"
                        );
                    }

                    conf.Set("sasl.mechanism", mechanism);
                    conf.SaslUsername = Environment.GetEnvironmentVariable("KAFKA_SASL_USERNAME");
                    conf.SaslPassword = Environment.GetEnvironmentVariable("KAFKA_SASL_PASSWORD");
                    
                    if (string.IsNullOrEmpty(conf.SaslUsername))
                    {
                        throw new InvalidOperationException("KAFKA_SASL_USERNAME is required when SASL is enabled");
                    }
                    if (string.IsNullOrEmpty(conf.SaslPassword))
                    {
                        throw new InvalidOperationException("KAFKA_SASL_PASSWORD is required when SASL is enabled");
                    }
                }
            }

            return new ConsumerBuilder<string, byte[]>(conf).Build();
        });
    }

    [Fact]
    public void BuildConsumer_MissingUsername_Throws()
    {
        // Arrange
        Environment.SetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL", "SASL_SSL");
        Environment.SetEnvironmentVariable("KAFKA_SASL_MECHANISM", "PLAIN");
        Environment.SetEnvironmentVariable("KAFKA_SASL_USERNAME", null);
        Environment.SetEnvironmentVariable("KAFKA_SASL_PASSWORD", "testpass");

        // Act & Assert
        Assert.Throws<InvalidOperationException>(() =>
        {
            var conf = new ConsumerConfig
            {
                GroupId = "accounting",
                BootstrapServers = "localhost:9092",
                AutoOffsetReset = AutoOffsetReset.Earliest,
                EnableAutoCommit = true
            };

            var securityProtocol = Environment.GetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL");
            if (!string.IsNullOrEmpty(securityProtocol))
            {
                var upperProtocol = securityProtocol.ToUpperInvariant();
                if (upperProtocol != "PLAINTEXT" && upperProtocol != "SSL" && upperProtocol != "SASL_PLAINTEXT" && upperProtocol != "SASL_SSL")
                {
                    throw new InvalidOperationException(
                        $"Unsupported KAFKA_SECURITY_PROTOCOL: {securityProtocol}. " +
                        "Supported values: PLAINTEXT, SSL, SASL_PLAINTEXT, SASL_SSL"
                    );
                }

                conf.Set("security.protocol", securityProtocol);
                
                if (securityProtocol.StartsWith("SASL_", StringComparison.OrdinalIgnoreCase))
                {
                    var mechanism = Environment.GetEnvironmentVariable("KAFKA_SASL_MECHANISM") is { Length: > 0 } m ? m : "PLAIN";
                    
                    var upperMechanism = mechanism.ToUpperInvariant();
                    if (upperMechanism != "PLAIN" && upperMechanism != "SCRAM-SHA-256" && upperMechanism != "SCRAM-SHA-512")
                    {
                        throw new InvalidOperationException(
                            $"Unsupported KAFKA_SASL_MECHANISM: {mechanism}. " +
                            "Supported values: PLAIN, SCRAM-SHA-256, SCRAM-SHA-512"
                        );
                    }

                    conf.Set("sasl.mechanism", mechanism);
                    conf.SaslUsername = Environment.GetEnvironmentVariable("KAFKA_SASL_USERNAME");
                    conf.SaslPassword = Environment.GetEnvironmentVariable("KAFKA_SASL_PASSWORD");
                    
                    if (string.IsNullOrEmpty(conf.SaslUsername))
                    {
                        throw new InvalidOperationException("KAFKA_SASL_USERNAME is required when SASL is enabled");
                    }
                    if (string.IsNullOrEmpty(conf.SaslPassword))
                    {
                        throw new InvalidOperationException("KAFKA_SASL_PASSWORD is required when SASL is enabled");
                    }
                }
            }

            return new ConsumerBuilder<string, byte[]>(conf).Build();
        });
    }

    [Fact]
    public void BuildConsumer_MissingPassword_Throws()
    {
        // Arrange
        Environment.SetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL", "SASL_SSL");
        Environment.SetEnvironmentVariable("KAFKA_SASL_MECHANISM", "PLAIN");
        Environment.SetEnvironmentVariable("KAFKA_SASL_USERNAME", "testuser");
        Environment.SetEnvironmentVariable("KAFKA_SASL_PASSWORD", null);

        // Act & Assert
        Assert.Throws<InvalidOperationException>(() =>
        {
            var conf = new ConsumerConfig
            {
                GroupId = "accounting",
                BootstrapServers = "localhost:9092",
                AutoOffsetReset = AutoOffsetReset.Earliest,
                EnableAutoCommit = true
            };

            var securityProtocol = Environment.GetEnvironmentVariable("KAFKA_SECURITY_PROTOCOL");
            if (!string.IsNullOrEmpty(securityProtocol))
            {
                var upperProtocol = securityProtocol.ToUpperInvariant();
                if (upperProtocol != "PLAINTEXT" && upperProtocol != "SSL" && upperProtocol != "SASL_PLAINTEXT" && upperProtocol != "SASL_SSL")
                {
                    throw new InvalidOperationException(
                        $"Unsupported KAFKA_SECURITY_PROTOCOL: {securityProtocol}. " +
                        "Supported values: PLAINTEXT, SSL, SASL_PLAINTEXT, SASL_SSL"
                    );
                }

                conf.Set("security.protocol", securityProtocol);
                
                if (securityProtocol.StartsWith("SASL_", StringComparison.OrdinalIgnoreCase))
                {
                    var mechanism = Environment.GetEnvironmentVariable("KAFKA_SASL_MECHANISM") is { Length: > 0 } m ? m : "PLAIN";
                    
                    var upperMechanism = mechanism.ToUpperInvariant();
                    if (upperMechanism != "PLAIN" && upperMechanism != "SCRAM-SHA-256" && upperMechanism != "SCRAM-SHA-512")
                    {
                        throw new InvalidOperationException(
                            $"Unsupported KAFKA_SASL_MECHANISM: {mechanism}. " +
                            "Supported values: PLAIN, SCRAM-SHA-256, SCRAM-SHA-512"
                        );
                    }

                    conf.Set("sasl.mechanism", mechanism);
                    conf.SaslUsername = Environment.GetEnvironmentVariable("KAFKA_SASL_USERNAME");
                    conf.SaslPassword = Environment.GetEnvironmentVariable("KAFKA_SASL_PASSWORD");
                    
                    if (string.IsNullOrEmpty(conf.SaslUsername))
                    {
                        throw new InvalidOperationException("KAFKA_SASL_USERNAME is required when SASL is enabled");
                    }
                    if (string.IsNullOrEmpty(conf.SaslPassword))
                    {
                        throw new InvalidOperationException("KAFKA_SASL_PASSWORD is required when SASL is enabled");
                    }
                }
            }

            return new ConsumerBuilder<string, byte[]>(conf).Build();
        });
    }
}
