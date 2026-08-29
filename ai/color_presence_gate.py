#!/usr/bin/env python3
"""Shared blue target-marker detector for V06 labels and runtime presence.

The detector intentionally answers only whether the configured blue marker is
present.  Its center is for dataset labels and diagnostics; runtime tracking
coordinates remain authoritative only when produced by the NPU.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class ColorGateConfig:
    """Candidate color-gate thresholds; freeze them on Validation only."""

    hue_low: int = 88
    hue_high: int = 118
    saturation_minimum: int = 120
    value_minimum: int = 100
    minimum_area: float = 400.0
    maximum_area: float = 5_000.0
    morphology_kernel_size: int = 3
    morphology_open_iterations: int = 1
    morphology_close_iterations: int = 1


@dataclass(frozen=True)
class TargetDetection:
    """Largest valid target marker in original camera coordinates."""

    center_x: int
    center_y: int
    area: float


@dataclass(frozen=True)
class ColorPresenceDetail:
    """Detailed result shared by label generation and runtime presence."""

    present: bool
    center_x: int | None
    center_y: int | None
    area: float
    confidence: float
    touches_edge: bool
    valid_blob_count: int

    def runtime_result(self) -> dict[str, bool | int | float | None]:
        """Return the V06 §8.1 runtime contract without diagnostic-only fields."""
        return {
            "present": self.present,
            "center_x": self.center_x,
            "center_y": self.center_y,
            "area": self.area,
            "confidence": self.confidence,
        }


def validate_config(config: ColorGateConfig) -> None:
    if not 0 <= config.hue_low <= 179 or not 0 <= config.hue_high <= 179:
        raise ValueError("Hue는 OpenCV 0~179 범위여야 합니다.")
    if not 0 <= config.saturation_minimum <= 255:
        raise ValueError("saturation_minimum은 0~255 범위여야 합니다.")
    if not 0 <= config.value_minimum <= 255:
        raise ValueError("value_minimum은 0~255 범위여야 합니다.")
    if config.minimum_area < 0 or config.maximum_area <= config.minimum_area:
        raise ValueError("Blob 면적 범위가 올바르지 않습니다.")
    if config.morphology_kernel_size < 1 or config.morphology_kernel_size % 2 == 0:
        raise ValueError("morphology_kernel_size는 양의 홀수여야 합니다.")
    if config.morphology_open_iterations < 0:
        raise ValueError("morphology_open_iterations는 0 이상이어야 합니다.")
    if config.morphology_close_iterations < 0:
        raise ValueError("morphology_close_iterations는 0 이상이어야 합니다.")


def build_target_marker_mask(
    frame_bgr: np.ndarray,
    hue_low: int = 88,
    hue_high: int = 118,
    saturation_minimum: int = 120,
    value_minimum: int = 100,
    morphology_kernel_size: int = 3,
    morphology_open_iterations: int = 1,
    morphology_close_iterations: int = 1,
) -> np.ndarray:
    """Build the shared HSV mask with morphological open and close."""
    config = ColorGateConfig(
        hue_low=hue_low,
        hue_high=hue_high,
        saturation_minimum=saturation_minimum,
        value_minimum=value_minimum,
        morphology_kernel_size=morphology_kernel_size,
        morphology_open_iterations=morphology_open_iterations,
        morphology_close_iterations=morphology_close_iterations,
    )
    validate_config(config)
    if frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3:
        raise ValueError(
            f"BGR HxWx3 형식이 필요하지만 {frame_bgr.shape} 형식이 입력됐습니다."
        )

    hue, saturation, value = cv2.split(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV))
    if hue_low <= hue_high:
        hue_match = (hue >= hue_low) & (hue <= hue_high)
    else:
        hue_match = (hue >= hue_low) | (hue <= hue_high)
    mask = (
        hue_match
        & (saturation >= saturation_minimum)
        & (value >= value_minimum)
    ).astype(np.uint8) * 255

    kernel = np.ones((morphology_kernel_size, morphology_kernel_size), dtype=np.uint8)
    if morphology_open_iterations:
        mask = cv2.morphologyEx(
            mask,
            cv2.MORPH_OPEN,
            kernel,
            iterations=morphology_open_iterations,
        )
    if morphology_close_iterations:
        mask = cv2.morphologyEx(
            mask,
            cv2.MORPH_CLOSE,
            kernel,
            iterations=morphology_close_iterations,
        )
    return mask


def detect_target_presence_detailed(
    frame_bgr: np.ndarray,
    config: ColorGateConfig = ColorGateConfig(),
) -> tuple[ColorPresenceDetail, np.ndarray]:
    """Detect the largest valid blob, including blobs touching a frame edge."""
    validate_config(config)
    mask = build_target_marker_mask(
        frame_bgr,
        hue_low=config.hue_low,
        hue_high=config.hue_high,
        saturation_minimum=config.saturation_minimum,
        value_minimum=config.value_minimum,
        morphology_kernel_size=config.morphology_kernel_size,
        morphology_open_iterations=config.morphology_open_iterations,
        morphology_close_iterations=config.morphology_close_iterations,
    )
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    candidates = [
        contour
        for contour in contours
        if config.minimum_area
        <= float(cv2.contourArea(contour))
        <= config.maximum_area
    ]
    if not candidates:
        return ColorPresenceDetail(False, None, None, 0.0, 0.0, False, 0), mask

    best = max(candidates, key=cv2.contourArea)
    moments = cv2.moments(best)
    if moments["m00"] == 0:
        return ColorPresenceDetail(False, None, None, 0.0, 0.0, False, len(candidates)), mask

    area = float(cv2.contourArea(best))
    center_x = int(round(moments["m10"] / moments["m00"]))
    center_y = int(round(moments["m01"] / moments["m00"]))
    frame_height, frame_width = mask.shape
    x, y, width, height = cv2.boundingRect(best)
    touches_edge = x <= 0 or y <= 0 or x + width >= frame_width or y + height >= frame_height

    # Confidence is diagnostic only. Presence is determined by the explicit HSV
    # and area gates above, not by this derived value.
    area_span = max(config.maximum_area - config.minimum_area, 1.0)
    area_confidence = min(1.0, max(0.0, (area - config.minimum_area) / area_span + 0.5))
    confidence = float(area_confidence)
    return (
        ColorPresenceDetail(
            True,
            center_x,
            center_y,
            area,
            confidence,
            touches_edge,
            len(candidates),
        ),
        mask,
    )


def detect_target_presence(
    frame_bgr: np.ndarray,
    config: ColorGateConfig = ColorGateConfig(),
) -> dict[str, bool | int | float | None]:
    """Return the V06 runtime presence contract."""
    detail, _ = detect_target_presence_detailed(frame_bgr, config=config)
    return detail.runtime_result()


def detect_target_marker(
    frame_bgr: np.ndarray,
    hue_low: int = 88,
    hue_high: int = 118,
    saturation_minimum: int = 120,
    value_minimum: int = 100,
    minimum_area: float = 400.0,
    maximum_area: float = 5_000.0,
) -> tuple[TargetDetection | None, np.ndarray]:
    """Backward-compatible label API backed by the same presence detector."""
    detail, mask = detect_target_presence_detailed(
        frame_bgr,
        config=ColorGateConfig(
            hue_low=hue_low,
            hue_high=hue_high,
            saturation_minimum=saturation_minimum,
            value_minimum=value_minimum,
            minimum_area=minimum_area,
            maximum_area=maximum_area,
        ),
    )
    if not detail.present or detail.center_x is None or detail.center_y is None:
        return None, mask
    return TargetDetection(detail.center_x, detail.center_y, detail.area), mask


def config_as_dict(config: ColorGateConfig) -> dict[str, int | float]:
    """Serialize the exact detector settings for manifests and threshold locks."""
    validate_config(config)
    return asdict(config)
