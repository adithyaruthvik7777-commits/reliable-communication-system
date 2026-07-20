"""FastAPI web app for the reliable communication system simulator."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from simulator import (
    ber_curve,
    compression_compare,
    pipeline_info,
    simulate_image,
    simulate_text,
    simulate_video,
)

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
SAMPLE_IMAGE = ROOT / "input_image.jpg"
SAMPLE_VIDEO = ROOT / "input_video.mp4"

app = FastAPI(title="Reliable Communication System", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class TextRequest(BaseModel):
    text: str = "Hello Communication System"
    source_coding: str = Field(default="huffman", pattern="^(none|huffman|lzw)$")
    channel_coding: str = Field(default="hamming", pattern="^(none|hamming|repetition)$")
    noise_p: float = Field(default=0.1, ge=0.0, le=0.5)
    repetition_n: int = Field(default=3, ge=3, le=9)
    seed: Optional[int] = 42


class BerRequest(BaseModel):
    text: str = "Hello Communication System"
    source_coding: str = Field(default="huffman", pattern="^(none|huffman|lzw)$")
    noise_levels: list[float] = Field(default_factory=lambda: [0.01, 0.05, 0.1, 0.15, 0.2])
    repetition_n: int = Field(default=3, ge=3, le=9)
    seed: Optional[int] = 42


class CompressionRequest(BaseModel):
    text: str = "Hello Communication System"


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/pipeline")
def get_pipeline():
    return pipeline_info()


@app.post("/api/simulate/text")
def api_simulate_text(body: TextRequest):
    try:
        return simulate_text(
            text=body.text,
            source_coding=body.source_coding,
            channel_coding=body.channel_coding,
            noise_p=body.noise_p,
            repetition_n=body.repetition_n,
            seed=body.seed,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/ber-curve")
def api_ber_curve(body: BerRequest):
    try:
        return ber_curve(
            text=body.text,
            source_coding=body.source_coding,
            noise_levels=body.noise_levels,
            repetition_n=body.repetition_n,
            seed=body.seed,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/compression")
def api_compression(body: CompressionRequest):
    return compression_compare(body.text)


@app.post("/api/simulate/image")
async def api_simulate_image(
    file: Optional[UploadFile] = File(None),
    use_sample: bool = Form(False),
    source_coding: str = Form("huffman"),
    channel_coding: str = Form("hamming"),
    noise_p: float = Form(0.1),
    repetition_n: int = Form(3),
    max_side: int = Form(96),
    seed: Optional[int] = Form(42),
):
    if source_coding not in {"none", "huffman", "lzw"}:
        raise HTTPException(400, "Invalid source_coding")
    if channel_coding not in {"none", "hamming", "repetition"}:
        raise HTTPException(400, "Invalid channel_coding")

    try:
        if use_sample:
            if not SAMPLE_IMAGE.exists():
                raise HTTPException(404, "Sample image not found")
            image_bytes = SAMPLE_IMAGE.read_bytes()
        elif file is not None:
            image_bytes = await file.read()
        else:
            raise HTTPException(400, "Provide a file or set use_sample=true")

        return simulate_image(
            image_bytes=image_bytes,
            source_coding=source_coding,
            channel_coding=channel_coding,
            noise_p=noise_p,
            repetition_n=repetition_n,
            max_side=max(32, min(max_side, 160)),
            seed=seed,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/simulate/video")
async def api_simulate_video(
    file: Optional[UploadFile] = File(None),
    use_sample: bool = Form(False),
    num_frames: int = Form(2),
    frame_size: int = Form(64),
    source_coding: str = Form("huffman"),
    channel_coding: str = Form("hamming"),
    noise_p: float = Form(0.1),
    repetition_n: int = Form(3),
    seed: Optional[int] = Form(42),
):
    if source_coding not in {"none", "huffman", "lzw"}:
        raise HTTPException(400, "Invalid source_coding")
    if channel_coding not in {"none", "hamming", "repetition"}:
        raise HTTPException(400, "Invalid channel_coding")

    try:
        if use_sample:
            if not SAMPLE_VIDEO.exists():
                raise HTTPException(404, "Sample video not found")
            video_bytes = SAMPLE_VIDEO.read_bytes()
        elif file is not None:
            video_bytes = await file.read()
        else:
            raise HTTPException(400, "Provide a file or set use_sample=true")

        return simulate_video(
            video_bytes=video_bytes,
            num_frames=max(1, min(num_frames, 4)),
            frame_size=max(32, min(frame_size, 96)),
            source_coding=source_coding,
            channel_coding=channel_coding,
            noise_p=noise_p,
            repetition_n=repetition_n,
            seed=seed,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


if STATIC.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("api:app", host="127.0.0.1", port=port, reload=True)
