// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0
import { Platform } from "react-native";
import { ResourceDetector } from "@opentelemetry/resources";
import {
  ATTR_DEVICE_ID,
  ATTR_DEVICE_MANUFACTURER,
  ATTR_DEVICE_MODEL_IDENTIFIER,
  ATTR_DEVICE_MODEL_NAME,
  ATTR_OS_BUILD_ID,
  ATTR_OS_NAME,
  ATTR_OS_TYPE,
  ATTR_OS_VERSION,
  OS_TYPE_VALUE_DARWIN,
  OS_TYPE_VALUE_LINUX,
} from "@opentelemetry/semantic-conventions/incubating";
import {
  getBuildIdSync,
  getDeviceId,
  getManufacturerSync,
  getModel,
  getSystemName,
  getSystemVersion,
  getUniqueIdSync,
} from "react-native-device-info";

const osType = () => {
  switch (Platform.OS) {
    case "ios":
      return OS_TYPE_VALUE_DARWIN;
    case "android":
      return OS_TYPE_VALUE_LINUX;
    default:
      return undefined;
  }
};

export const reactNativeDetector: ResourceDetector = {
  detect: () => {
    const type = osType();
    return {
      attributes: {
        [ATTR_DEVICE_ID]: getUniqueIdSync(),
        [ATTR_DEVICE_MANUFACTURER]: getManufacturerSync(),
        [ATTR_DEVICE_MODEL_IDENTIFIER]:
          Platform.OS === "android" ? getModel() : getDeviceId(),
        [ATTR_DEVICE_MODEL_NAME]: getModel(),
        [ATTR_OS_NAME]: getSystemName(),
        [ATTR_OS_VERSION]: getSystemVersion(),
        [ATTR_OS_BUILD_ID]: getBuildIdSync(),
        ...(type && { [ATTR_OS_TYPE]: type }),
      },
    };
  },
};
