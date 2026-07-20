"""Simulation helpers wrapping the existing coding / channel modules."""

from __future__ import annotations

import base64
import random
from typing import Any

import cv2
import numpy as np

from channel import bsc_channel
from channel_coding import (
    decode_hamming,
    decode_repetition,
    encode_hamming,
    encode_repetition,
)
from lzw import lzw_decode, lzw_encode
from metrics import accuracy, bit_error_rate, code_rate, compression_ratio
from source_coding import huffman_decode, huffman_encode
from utils import text_to_binary


def _apply_channel_coding(bits: str, scheme: str, repetition_n: int = 3) -> tuple[str, float]:
    if scheme == "hamming":
        encoded = encode_hamming(bits)
        return encoded, code_rate(len(bits), len(encoded))
    if scheme == "repetition":
        encoded = encode_repetition(bits, repetition_n)
        return encoded, code_rate(len(bits), len(encoded))
    return bits, 1.0


def _apply_channel_decoding(bits: str, scheme: str, repetition_n: int = 3) -> str:
    if scheme == "hamming":
        return decode_hamming(bits)
    if scheme == "repetition":
        return decode_repetition(bits, repetition_n)
    return bits


def _bytes_to_char_string(binary: str) -> str:
    chars = []
    for i in range(0, len(binary), 8):
        byte = binary[i : i + 8]
        if len(byte) == 8:
            chars.append(chr(int(byte, 2)))
    return "".join(chars)


def _char_string_to_binary(text: str) -> str:
    return "".join(format(ord(c), "08b") for c in text)


def _encode_source(payload: str, source: str) -> tuple[str, Any, dict[str, Any]]:
    """Return (bitstring_for_channel, decode_state, source_metrics)."""
    original_bits = text_to_binary(payload) if source != "raw" else payload

    if source == "huffman":
        encoded, tree = huffman_encode(payload)
        return encoded, {"tree": tree, "mode": "huffman"}, {
            "original_bits": len(text_to_binary(payload)),
            "compressed_bits": len(encoded),
            "compression_ratio": compression_ratio(text_to_binary(payload), encoded),
        }

    if source == "lzw":
        codes = lzw_encode(payload)
        # Pack LZW codes as 12-bit integers into a bitstring for the channel
        bitstring = "".join(format(c, "012b") for c in codes)
        return bitstring, {"codes": codes, "mode": "lzw"}, {
            "original_bits": len(text_to_binary(payload)),
            "compressed_bits": len(bitstring),
            "compression_ratio": len(text_to_binary(payload)) / len(bitstring) if bitstring else 0,
            "code_count": len(codes),
        }

    # raw binary path (payload already bits) or uncoded ASCII bits
    if source == "none":
        bits = text_to_binary(payload)
        return bits, {"mode": "none", "payload": payload}, {
            "original_bits": len(bits),
            "compressed_bits": len(bits),
            "compression_ratio": 1.0,
        }

    return original_bits, {"mode": "raw"}, {
        "original_bits": len(original_bits),
        "compressed_bits": len(original_bits),
        "compression_ratio": 1.0,
    }


def _decode_source(bits: str, state: dict[str, Any]) -> str:
    mode = state.get("mode")
    if mode == "huffman":
        try:
            return huffman_decode(bits, state["tree"])
        except Exception:
            return ""
    if mode == "lzw":
        # Re-parse 12-bit codes from noisy bitstring
        codes = []
        for i in range(0, len(bits) - (len(bits) % 12), 12):
            codes.append(int(bits[i : i + 12], 2))
        if not codes:
            return ""
        try:
            return lzw_decode(codes)
        except Exception:
            return ""
    if mode == "none":
        try:
            return "".join(
                chr(int(bits[i : i + 8], 2))
                for i in range(0, len(bits) - (len(bits) % 8), 8)
            )
        except Exception:
            return ""
    return bits


def simulate_text(
    text: str,
    source_coding: str = "huffman",
    channel_coding: str = "hamming",
    noise_p: float = 0.1,
    repetition_n: int = 3,
    seed: int | None = None,
) -> dict[str, Any]:
    if seed is not None:
        random.seed(seed)

    text = text or "Hello Communication System"
    original_bits = text_to_binary(text)

    encoded, state, source_meta = _encode_source(text, source_coding)
    channel_bits, rate = _apply_channel_coding(encoded, channel_coding, repetition_n)

    noisy = bsc_channel(channel_bits, noise_p)
    flipped = sum(a != b for a, b in zip(channel_bits, noisy))

    after_ecc = _apply_channel_decoding(noisy, channel_coding, repetition_n)
    # Trim/pad to source length for fair decode when padding occurred
    if len(after_ecc) > len(encoded):
        after_ecc = after_ecc[: len(encoded)]
    elif len(after_ecc) < len(encoded):
        after_ecc = after_ecc.ljust(len(encoded), "0")

    recovered = _decode_source(after_ecc, state)
    recovered_bits = text_to_binary(recovered) if recovered else ""

    return {
        "original_text": text,
        "recovered_text": recovered,
        "match": recovered == text,
        "source_coding": source_coding,
        "channel_coding": channel_coding,
        "noise_p": noise_p,
        "repetition_n": repetition_n,
        "metrics": {
            **source_meta,
            "code_rate": rate,
            "channel_bits": len(channel_bits),
            "bits_flipped": flipped,
            "flip_rate": flipped / len(channel_bits) if channel_bits else 0,
            "ber": bit_error_rate(original_bits, recovered_bits),
            "accuracy": accuracy(original_bits, recovered_bits),
            "char_accuracy": accuracy(text, recovered),
        },
        "preview": {
            "source_bits_sample": encoded[:96],
            "channel_bits_sample": channel_bits[:96],
            "noisy_bits_sample": noisy[:96],
        },
    }


def ber_curve(
    text: str,
    source_coding: str = "huffman",
    noise_levels: list[float] | None = None,
    repetition_n: int = 3,
    seed: int | None = 42,
) -> dict[str, Any]:
    noise_levels = noise_levels or [0.01, 0.05, 0.1, 0.15, 0.2]
    schemes = ["none", "hamming", "repetition"]
    curves: dict[str, list[float]] = {s: [] for s in schemes}

    for p in noise_levels:
        for scheme in schemes:
            run_seed = None if seed is None else seed + int(p * 1000) + hash(scheme) % 1000
            result = simulate_text(
                text=text,
                source_coding=source_coding,
                channel_coding=scheme,
                noise_p=p,
                repetition_n=repetition_n,
                seed=run_seed,
            )
            curves[scheme].append(result["metrics"]["ber"])

    return {"noise_levels": noise_levels, "curves": curves, "source_coding": source_coding}


def compression_compare(text: str) -> dict[str, Any]:
    text = text or "Default Message"
    binary = text_to_binary(text)
    huff, _ = huffman_encode(text)
    lzw_codes = lzw_encode(text)
    lzw_bits = len(lzw_codes) * 12
    lzw_ok = lzw_decode(lzw_codes) == text

    return {
        "text_length": len(text),
        "original_bits": len(binary),
        "methods": [
            {
                "name": "Uncoded ASCII",
                "compressed_bits": len(binary),
                "compression_ratio": 1.0,
            },
            {
                "name": "Huffman",
                "compressed_bits": len(huff),
                "compression_ratio": compression_ratio(binary, huff),
            },
            {
                "name": "LZW (12-bit codes)",
                "compressed_bits": lzw_bits,
                "compression_ratio": len(binary) / lzw_bits if lzw_bits else 0,
                "codes": len(lzw_codes),
                "roundtrip_ok": lzw_ok,
            },
        ],
    }


def _encode_image_array(
    gray: np.ndarray,
    source_coding: str,
    channel_coding: str,
    noise_p: float,
    repetition_n: int,
) -> tuple[np.ndarray, dict[str, Any]]:
    binary = "".join(format(int(p), "08b") for row in gray for p in row)
    payload = _bytes_to_char_string(binary)

    encoded, state, source_meta = _encode_source(payload, source_coding)
    channel_bits, rate = _apply_channel_coding(encoded, channel_coding, repetition_n)
    noisy = bsc_channel(channel_bits, noise_p)
    flipped = sum(a != b for a, b in zip(channel_bits, noisy))

    after_ecc = _apply_channel_decoding(noisy, channel_coding, repetition_n)
    if len(after_ecc) > len(encoded):
        after_ecc = after_ecc[: len(encoded)]
    elif len(after_ecc) < len(encoded):
        after_ecc = after_ecc.ljust(len(encoded), "0")

    recovered = _decode_source(after_ecc, state)
    recovered_binary = _char_string_to_binary(recovered)
    recovered_binary = recovered_binary[: len(binary)].ljust(len(binary), "0")

    pixels = [int(recovered_binary[i : i + 8], 2) for i in range(0, len(binary), 8)]
    size = gray.shape[0] * gray.shape[1]
    pixels = pixels[:size]
    if len(pixels) < size:
        pixels += [0] * (size - len(pixels))

    reconstructed = np.array(pixels, dtype=np.uint8).reshape(gray.shape)
    metrics = {
        **source_meta,
        "code_rate": rate,
        "channel_bits": len(channel_bits),
        "bits_flipped": flipped,
        "flip_rate": flipped / len(channel_bits) if channel_bits else 0,
        "ber": bit_error_rate(binary, recovered_binary),
        "accuracy": accuracy(binary, recovered_binary),
        "shape": list(gray.shape),
    }
    return reconstructed, metrics


def _image_to_b64(img: np.ndarray, display_size: int = 400) -> str:
    display = cv2.resize(img, (display_size, display_size), interpolation=cv2.INTER_NEAREST)
    ok, buf = cv2.imencode(".png", display)
    if not ok:
        return ""
    return "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def simulate_image(
    image_bytes: bytes,
    source_coding: str = "huffman",
    channel_coding: str = "hamming",
    noise_p: float = 0.1,
    repetition_n: int = 3,
    max_side: int = 96,
    seed: int | None = None,
) -> dict[str, Any]:
    if seed is not None:
        random.seed(seed)

    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError("Could not decode image")

    h, w = img.shape[:2]
    scale = min(1.0, max_side / max(h, w))
    if scale < 1.0:
        img = cv2.resize(
            img,
            (max(1, int(w * scale)), max(1, int(h * scale))),
            interpolation=cv2.INTER_AREA,
        )

    reconstructed, metrics = _encode_image_array(
        img, source_coding, channel_coding, noise_p, repetition_n
    )

    return {
        "original_image": _image_to_b64(img),
        "reconstructed_image": _image_to_b64(reconstructed),
        "source_coding": source_coding,
        "channel_coding": channel_coding,
        "noise_p": noise_p,
        "metrics": metrics,
    }


def simulate_video(
    video_bytes: bytes,
    num_frames: int = 2,
    frame_size: int = 64,
    source_coding: str = "huffman",
    channel_coding: str = "hamming",
    noise_p: float = 0.1,
    repetition_n: int = 3,
    seed: int | None = None,
) -> dict[str, Any]:
    if seed is not None:
        random.seed(seed)

    import os
    import tempfile

    fd, tmp_path = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)
    try:
        with open(tmp_path, "wb") as f:
            f.write(video_bytes)

        cap = cv2.VideoCapture(tmp_path)
        frames_out = []
        count = 0
        while cap.isOpened() and count < num_frames:
            ret, frame = cap.read()
            if not ret:
                break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.resize(gray, (frame_size, frame_size), interpolation=cv2.INTER_AREA)

            reconstructed, metrics = _encode_image_array(
                gray, source_coding, channel_coding, noise_p, repetition_n
            )
            frames_out.append(
                {
                    "index": count + 1,
                    "original_image": _image_to_b64(gray),
                    "reconstructed_image": _image_to_b64(reconstructed),
                    "metrics": metrics,
                }
            )
            count += 1
        cap.release()
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    if not frames_out:
        raise ValueError("Could not read any frames from video")

    return {
        "frame_count": len(frames_out),
        "frame_size": frame_size,
        "source_coding": source_coding,
        "channel_coding": channel_coding,
        "noise_p": noise_p,
        "frames": frames_out,
    }


def pipeline_info() -> dict[str, Any]:
    return {
        "name": "Reliable Communication System",
        "pipeline": [
            "Source",
            "Source Coding",
            "Channel Coding",
            "BSC Channel",
            "Channel Decoding",
            "Source Decoding",
            "Metrics",
        ],
        "source_coding": ["none", "huffman", "lzw"],
        "channel_coding": ["none", "hamming", "repetition"],
        "media": ["text", "image", "video"],
        "metrics": ["ber", "accuracy", "compression_ratio", "code_rate"],
    }
