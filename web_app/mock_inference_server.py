"""
Minimal FastAPI test backend for the Vue cervical AI screening frontend.

Run:
    uvicorn mock_inference_server:app --host 0.0.0.0 --port 8000 --reload

This file does not load the Swin-Transformer model. It only returns a
compatible response shape for local frontend testing.
"""

import hashlib
import time
from typing import List

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel


class PredictionResponse(BaseModel):
    prediction: int
    prediction_label: str
    normal_prob: float
    abnormal_prob: float
    inference_time: float
    num_images: int
    risk_level: str
    attention_weights: list[float]


app = FastAPI(
    title="Cervical Colposcopy AI Mock Inference Service",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health_check():
    return {
        "status": "ok",
        "service": "CervicalScreeningAI-Mock",
        "model": "Mock Swin-Transformer multi-image fusion",
    }


@app.get("/api/model_info")
async def model_info():
    return {
        "status": "ok",
        "checkpoint_name": "mock_swin_transformer_patient_binary.pth",
        "swin_variant": "swin_tiny_patch4_window7_224",
        "fusion_method": "attention_multi_instance",
        "img_size": 224,
        "inference_device": "mock-cpu",
        "val_metrics": {
            "auc": 0.9064,
            "accuracy": 0.7436,
            "f1": 0.6154,
            "sensitivity": 0.7917,
            "specificity": 0.7200,
        },
    }


@app.post("/api/predict", response_model=PredictionResponse)
async def predict(files: List[UploadFile] = File(...)):
    started = time.perf_counter()
    if not files:
        raise HTTPException(status_code=400, detail="请至少上传 1 张阴道镜图像")
    if len(files) > 10:
        raise HTTPException(status_code=400, detail="单次最多上传 10 张图像")

    allowed_types = {"image/jpeg", "image/png"}
    payload = bytearray()

    for file in files:
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail=f"文件 {file.filename} 格式不支持，仅允许 JPG/JPEG/PNG",
            )
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail=f"文件 {file.filename} 为空")
        if len(content) > 10 * 1024 * 1024:
            raise HTTPException(status_code=400, detail=f"文件 {file.filename} 超过 10MB 限制")
        payload.extend(content[:4096])

    digest = hashlib.sha256(payload).digest()
    base = digest[0] / 255
    image_count_adjustment = min(len(files), 4) * 0.035
    abnormal_prob = min(max(0.12 + base * 0.76 + image_count_adjustment, 0.03), 0.97)
    normal_prob = 1.0 - abnormal_prob
    prediction = int(abnormal_prob >= 0.5)

    raw_weights = [max(1, digest[i]) for i in range(len(files))]
    total_weight = float(sum(raw_weights))
    attention_weights = [round(weight / total_weight, 4) for weight in raw_weights]

    elapsed = time.perf_counter() - started
    return {
        "prediction": prediction,
        "prediction_label": "Abnormal" if prediction else "Normal",
        "normal_prob": round(normal_prob, 4),
        "abnormal_prob": round(abnormal_prob, 4),
        "inference_time": round(elapsed + 0.35, 4),
        "num_images": len(files),
        "risk_level": "High Risk" if abnormal_prob >= 0.75 else "Medium Risk" if prediction else "Low Risk",
        "attention_weights": attention_weights,
    }
