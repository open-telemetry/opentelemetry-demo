# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0


FROM ghcr.io/mlocati/php-extension-installer:2.13.4@sha256:584fcc217b94a10187367552f6571cd8680ee4bf22bd752f1087a7d55e35e7de AS installer

FROM docker.io/library/composer:2.11.3@sha256:5b2137f112f939a92788ceb5e55f54859d9dbf467a44037cf7760bdda949f365 AS vendor

WORKDIR /tmp/

COPY ./src/quote/composer.json ./src/quote/composer.lock ./

RUN composer install \
    --ignore-platform-reqs \
    --no-interaction \
    --no-plugins \
    --no-scripts \
    --no-dev \
    --prefer-dist

FROM docker.io/library/php:8.6.0-cli-alpine3.24@sha256:19c9ad299d11db9b15a2198c1e5aa8345b1907f0ac48731f50cf024d2b64221e

COPY --from=installer /usr/bin/install-php-extensions /usr/local/bin/

RUN install-php-extensions opcache pcntl

ARG PROTOBUF_VERSION=38.0-rc1
ARG OTEL_EXT_VERSION=1.5.0

# pecl cannot be installed while pear.php.net is down, so build protobuf
# (5.38.0RC1 is the first release that builds on PHP 8.6) and opentelemetry from GitHub sources.
RUN apk add --no-cache --virtual .build-deps $PHPIZE_DEPS \
    && mkdir -p /tmp/protobuf /tmp/otel \
    && curl -fsSL https://github.com/protocolbuffers/protobuf/archive/refs/tags/v${PROTOBUF_VERSION}.tar.gz \
        | tar -xz -C /tmp/protobuf --strip-components=1 \
            protobuf-${PROTOBUF_VERSION}/php/ext/google/protobuf protobuf-${PROTOBUF_VERSION}/third_party/utf8_range \
    && cp -r /tmp/protobuf/third_party /tmp/protobuf/php/ext/google/protobuf/ \
    && cd /tmp/protobuf/php/ext/google/protobuf \
    && phpize && ./configure --enable-protobuf && make -j"$(nproc)" && make install \
    && curl -fsSL https://github.com/open-telemetry/opentelemetry-php-instrumentation/archive/refs/tags/${OTEL_EXT_VERSION}.tar.gz \
        | tar -xz -C /tmp/otel --strip-components=1 \
    && cd /tmp/otel/ext \
    && phpize && ./configure --enable-opentelemetry && make -j"$(nproc)" && make install \
    && docker-php-ext-enable protobuf opentelemetry \
    && cd / && rm -rf /tmp/protobuf /tmp/otel \
    && apk del .build-deps

WORKDIR /var/www

USER www-data

COPY --from=vendor /tmp/vendor/ vendor/

COPY ./src/quote/app/ app/
COPY ./src/quote/public/ public/
COPY ./src/quote/src/ src/

ARG QUOTE_PORT=8090
EXPOSE ${QUOTE_PORT}

CMD ["php", "public/index.php"]
