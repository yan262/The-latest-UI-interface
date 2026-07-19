"""
================================================================================
宫颈癌阴道镜AI筛查 — FastAPI 推理服务（真实 Swin-Transformer 模型）
================================================================================

模型：Swin-T + Attention Multi-Instance Fusion
训练：5 折交叉验证，best_model.pth（Val AUC = 0.9064）

启动方式：
  python backend_server.py
  或
  uvicorn backend_server:app --host 0.0.0.0 --port 8000 --reload

API 文档（自动生成）：
  http://localhost:8000/docs
================================================================================
"""

import os
import sys
import time
import shutil
import tempfile
import re
import glob as glob_mod
from pathlib import Path
from datetime import datetime
from contextlib import asynccontextmanager

# ---- 将父目录加入 sys.path，以便导入项目模块 ----
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app_config import get_settings
from auth_routes import auth_router
from database import initialize_database



# ============================================================================
# Pydantic 响应模型
# ============================================================================
class PredictionResponse(BaseModel):
    """推理结果响应体 — 与前端 resultData 字段一一对应"""
    prediction:         int             # 0=Normal, 1=Abnormal
    prediction_label:   str             # "Normal" 或 "Abnormal"
    normal_prob:        float           # Normal 预测概率 [0, 1]
    abnormal_prob:      float           # Abnormal 预测概率 [0, 1]
    inference_time:     float           # 推理耗时（秒）
    num_images:         int             # 实际参与推理的图像张数
    risk_level:         str             # 风险等级文字描述
    attention_weights:  list[float]     # 每张图像的注意力权重（可解释性）

    class Config:
        json_schema_extra = {
            "example": {
                "prediction":        1,
                "prediction_label":  "Abnormal",
                "normal_prob":       0.23,
                "abnormal_prob":     0.77,
                "inference_time":    1.35,
                "num_images":        4,
                "risk_level":        "高风险 (High Risk)",
                "attention_weights": [0.35, 0.28, 0.22, 0.15],
            }
        }


# ============================================================================
# 全局：加载模型（启动时执行一次）
# ============================================================================
DEVICE = None
MODEL = None

# 模型元数据缓存（启动时填充）
MODEL_META = {}

CHECKPOINT_DIR = os.path.join(PROJECT_ROOT, "output", "checkpoints")


def _load_ml_runtime():
    """Import and configure ML dependencies only when inference is requested."""
    import torch
    import config
    from model import build_model

    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    return torch, config, build_model, device


def _parse_checkpoint_timestamp(filename: str):
    """
    从文件名中提取时间戳。
    支持格式: best_model_YYYYMMDD_HHMMSS.pth
    返回 datetime 对象或 None。
    """
    m = re.search(r"(\d{8})_(\d{6})", filename)
    if m:
        try:
            return datetime.strptime(f"{m.group(1)}_{m.group(2)}", "%Y%m%d_%H%M%S")
        except ValueError:
            return None
    return None


def get_latest_checkpoint(checkpoint_dir: str = None) -> str:
    """
    扫描 checkpoints 目录，返回最新的模型文件路径。

    优先级:
      1. 带时间戳的完整 checkpoint（含 optimizer_state_dict），按时间戳排序取最新
      2. 回退到 best_model.pth（轻量推理副本）
      3. 回退到任意 .pth 文件（按修改时间排序）

    Returns:
        最新 checkpoint 的绝对路径

    Raises:
        FileNotFoundError: 目录为空或不存在
    """
    if checkpoint_dir is None:
        checkpoint_dir = CHECKPOINT_DIR

    if not os.path.isdir(checkpoint_dir):
        raise FileNotFoundError(f"Checkpoint 目录不存在: {checkpoint_dir}")

    # 收集所有 .pth 文件
    all_pth = glob_mod.glob(os.path.join(checkpoint_dir, "*.pth"))
    if not all_pth:
        raise FileNotFoundError(f"Checkpoint 目录为空: {checkpoint_dir}")

    # 优先选带时间戳的完整 checkpoint（> 1MB 的视为完整 checkpoint）
    timestamped = []
    for p in all_pth:
        fname = os.path.basename(p)
        ts = _parse_checkpoint_timestamp(fname)
        fsize_mb = os.path.getsize(p) / (1024 * 1024)
        if ts is not None and fsize_mb > 10:  # > 10MB = 完整 checkpoint
            timestamped.append((ts, p))

    if timestamped:
        # 按时间戳降序，取最新
        timestamped.sort(key=lambda x: x[0], reverse=True)
        return timestamped[0][1]

    # 回退: best_model.pth
    best = os.path.join(checkpoint_dir, "best_model.pth")
    if os.path.exists(best) and os.path.getsize(best) > 1024:  # > 1KB
        return best

    # 最终回退: 按修改时间取最新的 .pth
    all_pth.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return all_pth[0]


def load_model(checkpoint_path: str = None):
    """
    加载训练好的 Swin-Transformer 模型。

    优先自动检测最新带时间戳的完整 checkpoint；
    回退到 best_model.pth（标准训练的最佳模型轻量副本）。

    5 折交叉验证结果参考（各折 Test AUC）：
      Fold 1: 0.8000 | Fold 2: 0.8963 | Fold 3: 0.9231
      Fold 4: 0.9028 | Fold 5: 0.7969
      平均:    0.8638 ± 0.0522
    """
    global DEVICE, MODEL, MODEL_META

    torch, config, build_model, DEVICE = _load_ml_runtime()

    # 自动检测最新 checkpoint
    if checkpoint_path is None:
        checkpoint_path = get_latest_checkpoint()
        print(f"  [auto] 自动检测最新 checkpoint: {os.path.basename(checkpoint_path)}")
    else:
        if not os.path.exists(checkpoint_path):
            raise FileNotFoundError(
                f"模型文件不存在: {checkpoint_path}\n"
                f"请确认已运行 train.py 完成模型训练。"
            )

    print("=" * 60)
    print("  加载 Swin-Transformer 模型...")
    print("=" * 60)

    # 构建模型架构
    print(f"  [1/3] 构建模型架构: {config.SWIN_VARIANT} + {config.FUSION_METHOD} fusion")
    MODEL = build_model(device=DEVICE)

    # 加载预训练权重
    print(f"  [2/3] 加载权重: {checkpoint_path}")
    print(f"        文件大小: {os.path.getsize(checkpoint_path) / (1024 * 1024):.1f} MB")
    checkpoint = torch.load(checkpoint_path, map_location=DEVICE, weights_only=False)
    MODEL.load_state_dict(checkpoint["model_state_dict"])
    MODEL.eval()

    # 提取元数据
    val_metrics = checkpoint.get("val_metrics", {})
    config_sum = checkpoint.get("config_summary", {})
    epoch = checkpoint.get("epoch", config_sum.get("best_epoch", "N/A"))

    # 缓存模型元数据（供 /api/model_info 使用）
    MODEL_META = {
        "checkpoint_path":    str(checkpoint_path),
        "checkpoint_name":    os.path.basename(checkpoint_path),
        "checkpoint_size_mb": round(os.path.getsize(checkpoint_path) / (1024 * 1024), 1),
        "epoch":              epoch,
        "swin_variant":       config_sum.get("swin_variant", config.SWIN_VARIANT),
        "fusion_method":      config_sum.get("fusion_method", config.FUSION_METHOD),
        "img_size":           config_sum.get("img_size", config.IMG_SIZE),
        "val_metrics": {
            "auc":         round(float(val_metrics.get("auc", 0)), 4),
            "accuracy":    round(float(val_metrics.get("accuracy", 0)), 4),
            "precision":   round(float(val_metrics.get("precision", 0)), 4),
            "recall":      round(float(val_metrics.get("recall", 0)), 4),
            "f1":          round(float(val_metrics.get("f1", 0)), 4),
            "sensitivity": round(float(val_metrics.get("sensitivity", 0)), 4),
            "specificity": round(float(val_metrics.get("specificity", 0)), 4),
            "loss":        round(float(val_metrics.get("loss", 0)), 4),
        },
        "inference_device": str(DEVICE),
        "loaded_at":        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    # 打印模型信息
    print(f"  [3/3] 模型就绪 (epoch {epoch})")
    print(f"        验证集 AUC:  {val_metrics.get('auc', 'N/A'):.4f}")
    print(f"        验证集 F1:   {val_metrics.get('f1', 'N/A'):.4f}")
    print(f"        验证集 Acc:  {val_metrics.get('accuracy', 'N/A'):.4f}")
    print(f"        推理设备:    {DEVICE}")
    print(f"        Swin 变体:   {config_sum.get('swin_variant', config.SWIN_VARIANT)}")
    print(f"        融合方法:    {config_sum.get('fusion_method', config.FUSION_METHOD)}")
    print(f"        图像尺寸:    {config_sum.get('img_size', config.IMG_SIZE)}")
    print("=" * 60)


# ============================================================================
# 真实推理函数
# ============================================================================
def run_inference(image_bytes_list: list[bytes]) -> dict:
    """
    使用 Swin-Transformer 模型对患者多张阴道镜图像进行推理。

    流程：
      1. 将 bytes 写入临时文件（模型需要文件路径读取）
      2. 调用 inference.predict_single_patient() 进行推理
      3. 清理临时文件
      4. 格式化返回结果

    Args:
        image_bytes_list: 每张图像的原始字节列表

    Returns:
        预测结果字典（字段见 PredictionResponse）
    """
    if MODEL is None:
        raise RuntimeError("模型尚未加载，请先调用 load_model()")

    from inference import predict_single_patient

    # ---- Step 1: 将 bytes 写入临时目录 ----
    tmp_dir = tempfile.mkdtemp(prefix="cervical_inference_")
    image_paths = []

    try:
        for i, img_bytes in enumerate(image_bytes_list):
            # 根据文件头推断扩展名
            ext = ".jpg"  # 默认
            if img_bytes[:4] == b"\x89PNG":
                ext = ".png"
            elif img_bytes[:2] == b"\xff\xd8":
                ext = ".jpg"

            path = os.path.join(tmp_dir, f"img_{i:02d}{ext}")
            with open(path, "wb") as f:
                f.write(img_bytes)
            image_paths.append(path)

        # ---- Step 2: 模型推理 ----
        result = predict_single_patient(
            MODEL, image_paths, DEVICE, return_attention=True,
        )

        # ---- Step 3: 格式化返回结果 ----
        # predict_single_patient 返回的 probability 是异常概率
        abnormal_prob = round(float(result["probability"]), 4)
        normal_prob = round(1.0 - abnormal_prob, 4)

        # 注意力权重处理（可能为 None）
        attn = result.get("attention_weights")
        if attn is not None:
            attn = [round(float(w), 4) for w in attn]
        else:
            attn = []

        return {
            "prediction":        int(result["prediction"]),
            "prediction_label":  str(result["prediction_label"]),
            "normal_prob":       normal_prob,
            "abnormal_prob":     abnormal_prob,
            "num_images":        int(result["num_images"]),
            "risk_level":        str(result["risk_level"]),
            "attention_weights": attn,
        }

    finally:
        # ---- Step 4: 清理临时文件 ----
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ============================================================================
# API 路由
# ============================================================================
async def predict(files: list[UploadFile] = File(..., description="患者多张阴道镜图像（3~4张）")):
    """
    ## 患者级阴道镜AI筛查推理

    接收同一患者的多张阴道镜图像（支持 1~10 张），返回二分类预测结果。

    ### 请求格式
    - Content-Type: `multipart/form-data`
    - 字段名: `files`（可重复，每张图像一个 file）

    ### 文件要求
    - 格式: JPG / JPEG / PNG
    - 建议: 同一患者的 3~4 张不同醋酸/碘染色阶段图像
    - 单张大小: ≤ 10MB

    ### 返回字段说明
    | 字段 | 类型 | 说明 |
    |------|------|------|
    | prediction | int | 0=Normal, 1=Abnormal |
    | prediction_label | str | "Normal" 或 "Abnormal" |
    | normal_prob | float | 正常预测概率 [0,1] |
    | abnormal_prob | float | 异常预测概率 [0,1] |
    | inference_time | float | 推理耗时（秒）|
    | risk_level | str | 风险等级描述 |
    | attention_weights | list[float] | 每张图像的注意力权重 |
    """
    # ---- 校验文件数量 ----
    if not files:
        raise HTTPException(status_code=400, detail="请至少上传 1 张阴道镜图像")

    if len(files) > 10:
        raise HTTPException(status_code=400, detail="单次最多上传 10 张图像")

    # ---- 校验文件格式 ----
    allowed_content_types = {"image/jpeg", "image/png"}
    for f in files:
        if f.content_type and f.content_type not in allowed_content_types:
            raise HTTPException(
                status_code=400,
                detail=f"文件 '{f.filename}' 格式不支持（仅允许 JPG/JPEG/PNG），收到: {f.content_type}",
            )

    # ---- 读取所有图像字节 ----
    image_bytes_list = []
    for f in files:
        try:
            content = await f.read()
            if len(content) == 0:
                raise HTTPException(status_code=400, detail=f"文件 '{f.filename}' 为空")
            if len(content) > 10 * 1024 * 1024:  # 10MB
                raise HTTPException(status_code=400, detail=f"文件 '{f.filename}' 超过 10MB 限制")
            image_bytes_list.append(content)
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"读取文件 '{f.filename}' 失败: {str(e)}")

    # ---- 执行推理（计时） ----
    t_start = time.perf_counter()

    try:
        result = run_inference(image_bytes_list)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"推理过程异常: {str(e)}")

    t_end = time.perf_counter()
    result["inference_time"] = round(t_end - t_start, 4)

    return result


async def health_check():
    """健康检查端点"""
    return {
        "status":   "ok",
        "service":  "CervicalScreeningAI",
        "version":  "1.0.0",
        "device":   str(DEVICE) if DEVICE is not None else "not_loaded",
        "model":    "Swin-T + Attention Fusion",
    }


async def model_info():
    """
    模型信息端点 — 返回当前加载模型的完整元数据。

    数据来自 load_model() 时缓存的 MODEL_META，
    无需重新读取 checkpoint 文件。
    """
    if not MODEL_META:
        return {
            "status": "no_model_loaded",
            "message": "模型尚未加载，请先调用 load_model()",
        }
    return {
        **MODEL_META,
        "status": "ok",
    }


def register_inference_routes(app_instance: FastAPI) -> None:
    app_instance.post("/api/predict", response_model=PredictionResponse)(predict)
    app_instance.get("/api/health")(health_check)
    app_instance.get("/api/model_info")(model_info)


def create_app(
    database_path: str | None = None,
    load_static: bool = True,
    load_model_on_startup: bool | None = None,
) -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        initialize_database(app_instance.state.database_path)
        if app_instance.state.load_model_on_startup:
            load_model()
        yield

    app_instance = FastAPI(
        title="宫颈癌阴道镜AI筛查推理服务",
        description="""
## Swin-Transformer 多图融合患者级二分类模型

- **模型**: Swin-T + Attention-based Multi-Instance Fusion
- **任务**: Normal(正常) / Abnormal(异常, 含LSIL/HSIL/Cancer)
- **数据集**: IARCImageBankColpo 国际癌症研究机构阴道镜图像库
- **输入**: 单患者 3~4 张阴道镜图像
- **输出**: 二分类标签 + 两类预测概率 + 推理耗时 + 注意力权重
        """,
        version="1.0.0",
        lifespan=lifespan,
    )
    app_instance.state.database_path = database_path or settings.database_path
    app_instance.state.load_model_on_startup = (
        settings.load_model_on_startup if load_model_on_startup is None else load_model_on_startup
    )
    app_instance.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins) or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app_instance.include_router(auth_router)
    register_inference_routes(app_instance)
    if load_static:
        frontend_dir = Path(__file__).parent / "vue_frontend" / "dist"
        if frontend_dir.is_dir():
            app_instance.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="static")
    return app_instance


app = create_app()


# ============================================================================
# 启动入口
# ============================================================================
if __name__ == "__main__":
    import uvicorn

    # 启动时加载模型
    print(f"\n  Frontend: http://localhost:8000")
    print(f"  API docs: http://localhost:8000/docs")
    print(f"  Health:   http://localhost:8000/api/health")
    print(f"  Model info: http://localhost:8000/api/model_info")
    print(f"  当前模型: {MODEL_META.get('checkpoint_name', 'N/A')}")
    print("=" * 60)

    uvicorn.run(app, host="0.0.0.0", port=8000)
