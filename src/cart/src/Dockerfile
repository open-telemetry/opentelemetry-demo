# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0
# Copyright 2021 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# https://mcr.microsoft.com/v2/dotnet/sdk/tags/list
FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:11.0.101@sha256:6a14ece77c00a311b43289dd63ba7ae5aec70242374648fb9c32e629a1434f7d AS base
ARG TARGETARCH

WORKDIR /usr/src/app/

COPY ./src/cart/ ./
COPY ./pb/ ./pb/

RUN dotnet restore ./tests/cart.tests.csproj --locked-mode

FROM base AS test

RUN dotnet test --project ./tests/cart.tests.csproj --no-restore --configuration Release \
  && touch /tmp/cart-tests-passed

FROM base AS builder

# BuildKit skips unused stages, so depend on the test marker to require tests before building the release.
COPY --from=test /tmp/cart-tests-passed /tmp/cart-tests-passed

RUN dotnet publish ./src/cart.csproj -r linux-musl-$TARGETARCH --no-restore -o /cart

# -----------------------------------------------------------------------------

# https://mcr.microsoft.com/v2/dotnet/runtime-deps/tags/list
FROM ghcr.io/grpc-ecosystem/grpc-health-probe:v0.4.64@sha256:d2a1e6ee25c7c16a7b4f259a95b00cd1c0c55d005a873254d35a88f4fd4db491 AS grpc-health-probe

FROM mcr.microsoft.com/dotnet/runtime-deps:11.0.1-alpine3.24@sha256:2e83f615eba9c3f3cdb95d0ea6599ac427589c9cdb1eeb79132954b2dca9a18f

WORKDIR /usr/src/app/
COPY --from=builder /cart/ ./
COPY --from=grpc-health-probe /ko-app/grpc-health-probe /bin/grpc_health_probe

ENV DOTNET_HOSTBUILDER__RELOADCONFIGONCHANGE=false

ARG CART_PORT=7070
EXPOSE ${CART_PORT}
ENTRYPOINT [ "./cart" ]
