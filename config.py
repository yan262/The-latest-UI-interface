"""
==============================================================================
Kaggle Colposcopy Images 阴道镜宫颈癌筛查 — 全局配置文件
==============================================================================
任务：图像级二分类（Normal / Abnormal）
主干：Swin Transformer (Swin-T)
输入：单张阴道镜图像
数据集：Kaggle Colposcopy Images (已预划分 Train/Test/Validation)
==============================================================================
"""

import os
from datetime import datetime

# ==================== 路径配置 ====================
# 数据集根目录（已预划分为 Train / Test / Validation）
DATA_ROOT = r"E:\My_dataset\DataSet\Kaggle Colposcopy Images\Dataset Colposcopy images\Splitdata"

# 各子集路径
TRAIN_DIR = os.path.join(DATA_ROOT, "Train")
VAL_DIR   = os.path.join(DATA_ROOT, "Validation")
TEST_DIR  = os.path.join(DATA_ROOT, "Test")

# 工程输出根目录
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output")
CHECKPOINT_DIR = os.path.join(OUTPUT_DIR, "checkpoints")
LOG_DIR = os.path.join(OUTPUT_DIR, "logs")
RESULT_DIR = os.path.join(OUTPUT_DIR, "results")

# 自动创建输出目录
for _d in [OUTPUT_DIR, CHECKPOINT_DIR, LOG_DIR, RESULT_DIR]:
    os.makedirs(_d, exist_ok=True)

# ==================== 标签映射 ====================
# 二分类：Normal=0, Abnormal=1
CATEGORY_TO_LABEL = {
    "Normal":   0,
    "Abnormal": 1,
}

LABEL_NAMES = {0: "Normal", 1: "Abnormal"}

# ==================== 数据预处理参数 ====================
# 统一输入尺寸 (H, W) —— Swin-T 官方推荐 224×224
IMG_SIZE = 224

# 归一化参数：ImageNet 统计值（与 Swin 预训练权重一致）
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD  = [0.229, 0.224, 0.225]

# 每样本图像数（Kaggle 数据集为单张图像，非患者级多图）
MAX_IMAGES_PER_PATIENT = 1

# ==================== 随机种子（保证可复现） ====================
RANDOM_SEED = 42

# K 折交叉验证
K_FOLDS = 5

# ==================== 数据增强（阴道镜专用） ====================
AUGMENTATION = {
    # 训练阶段增强（不破坏病灶特征的温和增强）
    "train": {
        "RandomHorizontalFlip": {"p": 0.5},
        "RandomVerticalFlip":   {"p": 0.3},        # 阴道镜上下翻转现实存在（不同体位）
        "RandomRotation":       {"degrees": 15},    # 小角度旋转（≤15°，模拟探头微调）
        "ColorJitter": {
            "brightness": 0.15,  # 轻微亮度变化（不同光源）
            "contrast":   0.15,  # 轻微对比度变化
            "saturation": 0.1,   # 饱和度变化保守（避免改变醋酸白染色特征）
            "hue":        0.02,  # 色相变化极小（醋酸白/Iodine染色颜色有诊断意义）
        },
        "RandomAffine": {
            "degrees": 10,
            "translate": (0.05, 0.05),  # 小幅平移
            "scale": (0.95, 1.05),       # 小幅缩放
        },
    },
    # 验证/测试阶段：仅做归一化，不做数据增强
    "val_test": {},
}

# ==================== 模型配置 ====================
# Swin Transformer 变体选择：'swin_t' 或 'swin_s'
SWIN_VARIANT = "swin_t"  # 轻量级 Swin-T

# Swin-T 与 Swin-S 的具体配置
SWIN_CONFIGS = {
    "swin_t": {
        "model_fn":       "swin_t",   # torchvision.models.swin_t
        "embed_dim":      96,
        "depths":         [2, 2, 6, 2],
        "num_heads":      [3, 6, 12, 24],
        "window_size":    7,
        "drop_path_rate": 0.1,   # 用较高的 drop_path 防过拟合
    },
    "swin_s": {
        "model_fn":       "swin_s",   # torchvision.models.swin_s
        "embed_dim":      96,
        "depths":         [2, 2, 18, 2],
        "num_heads":      [3, 6, 12, 24],
        "window_size":    7,
        "drop_path_rate": 0.2,
    },
}

# 是否加载 ImageNet 预训练权重
USE_PRETRAINED = True

# 多图融合方法：'attention' (注意力融合, 推荐) 或 'mean' (全局平均池化) 或 'max' (最大池化)
FUSION_METHOD = "attention"

# 注意力融合隐层维度
ATTENTION_HIDDEN_DIM = 128

# 分类头 Dropout 率
CLASSIFIER_DROPOUT = 0.5

# ==================== 训练配置 ====================
# 批次大小
BATCH_SIZE = 16  # 图像级训练，可适当增大 batch

# 训练轮次
NUM_EPOCHS = 80

# 学习率（Swin + 预训练权重，推荐较小学习率微调）
LEARNING_RATE = 1e-4

# 骨干网络学习率倍数（骨干使用更小学习率，分类头用正常学习率）
BACKBONE_LR_FACTOR = 0.1

# 优化器参数
WEIGHT_DECAY = 1e-4       # 权重衰减
ADAM_BETAS = (0.9, 0.999)
ADAM_EPS = 1e-8

# 学习率调度器
LR_SCHEDULER = "cosine"   # CosineAnnealingLR
WARMUP_EPOCHS = 5         # 学习率 warmup
MIN_LR = 1e-7

# 早停策略
EARLY_STOPPING_PATIENCE = 15  # 验证集 AUC 连续 N 轮不提升则停止
EARLY_STOPPING_MIN_DELTA = 0.001

# 混合精度训练
USE_AMP = True  # 使用 Automatic Mixed Precision 节省显存

# 梯度裁剪
GRAD_CLIP_NORM = 1.0

# ==================== 损失函数配置 ====================
# 类别权重（用于 BCEWithLogitsLoss 的 pos_weight）
# Train: Normal=1006, Abnormal=816 → pos_weight ≈ 1006/816 ≈ 1.23
POS_WEIGHT = 1.23

# ==================== 推理配置 ====================
# 推理时 batch size
INFERENCE_BATCH_SIZE = 1

# 分类阈值（sigmoid 后）
CLASSIFICATION_THRESHOLD = 0.5

# ==================== 日志配置 ====================
LOG_INTERVAL = 10  # 每 N 个 batch 打印一次训练日志

# 当前运行时间戳（用于区分不同实验输出）
RUN_TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
