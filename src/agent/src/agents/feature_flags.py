#!/usr/bin/python

# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import os

from openfeature import api
from openfeature.contrib.hook.opentelemetry import TracingHook
from openfeature.contrib.provider.flagd import FlagdProvider
from openfeature.contrib.provider.ofrep import OFREPProvider


def init_feature_flags() -> None:
    protocol = (os.environ.get("FLAGD_PROTOCOL") or "grpc").strip().lower()
    host = os.environ.get("FLAGD_HOST") or "flagd"
    if protocol == "grpc":
        provider = FlagdProvider(
            host=host,
            port=int(os.environ.get("FLAGD_PORT") or 8013),
        )
    elif protocol == "ofrep":
        provider = OFREPProvider(base_url=os.environ["OFREP_ENDPOINT"])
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
