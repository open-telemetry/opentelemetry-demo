# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

FROM --platform=${BUILDPLATFORM} mcr.microsoft.com/dotnet/sdk:11.0.101@sha256:2a660309f71c98a08ed4f643fa97af262918c1ceb692121c05b08ad9b5e36e01 AS restore
WORKDIR /src
COPY ["/src/accounting/", "Accounting/"]
COPY ["/pb/", "/pb/"]
RUN dotnet restore "./Accounting/Accounting.csproj" --locked-mode
RUN dotnet restore "./Accounting/tests/Accounting.Tests.csproj" --locked-mode

# -----------------------------------------------------------------------------

FROM restore AS test
WORKDIR "/src/Accounting"
RUN dotnet test --project ./tests/Accounting.Tests.csproj --no-restore --configuration Release \
  && touch /tmp/accounting-tests-passed

# -----------------------------------------------------------------------------

FROM restore AS builder
ARG TARGETARCH
ARG BUILD_CONFIGURATION=Release
RUN dotnet build "./Accounting/Accounting.csproj" -r linux-$TARGETARCH -c $BUILD_CONFIGURATION --no-restore -o /app/build

# -----------------------------------------------------------------------------

FROM builder AS publish
# BuildKit skips unused stages, so depend on the test marker to require tests before publishing.
COPY --from=test /tmp/accounting-tests-passed /tmp/accounting-tests-passed
ARG TARGETARCH
ARG BUILD_CONFIGURATION=Release
RUN dotnet publish "./Accounting/Accounting.csproj" -r linux-$TARGETARCH -c $BUILD_CONFIGURATION --no-restore -o /app/publish /p:UseAppHost=false

# -----------------------------------------------------------------------------

FROM mcr.microsoft.com/dotnet/aspnet:11.0.1@sha256:5cc5fe85eb117efd296c76547c44d24ff2aea1e90000a881f0a1c15748efda60
USER app
WORKDIR /app
COPY --from=publish /app/publish .

USER root
RUN mkdir -p "/var/log/opentelemetry/dotnet"
RUN chown app "/var/log/opentelemetry/dotnet"
RUN chown app "/app/instrument.sh"
USER app
ENV OTEL_DOTNET_AUTO_TRACES_ADDITIONAL_SOURCES=Accounting.Consumer

ENTRYPOINT ["./instrument.sh", "dotnet", "Accounting.dll"]
