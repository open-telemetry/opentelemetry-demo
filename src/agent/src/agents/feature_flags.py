#!/usr/bin/python

# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import os

from openfeature import api
from openfeature.contrib.hook.opentelemetry import TracingHook
from openfeature.contrib.provider.flagd import FlagdProvider
from openfeature.contrib.provider.ofrep import OFREPProvider


def init_feature_flags() -> None:
    protocol = os.environ.get("FLAGD_PROTOCOL", "grpc")
    if protocol == "grpc":
        provider = FlagdProvider(
            host=os.environ.get("FLAGD_HOST", "flagd"),
            port=int(os.environ.get("FLAGD_PORT", 8013)),
        )
    elif protocol == "ofrep":
        host = os.environ.get("FLAGD_HOST", "flagd")
        port = os.environ.get("FLAGD_OFREP_PORT", "8016")
        provider = OFREPProvider(base_url=f"http://{host}:{port}")
    else:
        raise ValueError(
            f"Unsupported FLAGD_PROTOCOL: {protocol}. "
            "Supported values: grpc, ofrep"
        )
    api.set_provider(provider)
    api.add_hooks([TracingHook()])


def get_int_feature_flag(flag_name: str, default: int = 0) -> int:
    client = api.get_client()
    return client.get_integer_value(flag_name, default)
