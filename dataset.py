"""
==============================================================================
Kaggle Colposcopy Images 阴道镜数据集 — 图像级 Dataset 类
==============================================================================
核心设计：
  - 数据集已预划分为 Train / Test / Validation，每个子集内含 Normal/Abnormal 两个文件夹
  - 每张图像为独立样本（图像级分类，非患者级多图融合）
  - 输出格式兼容原有的 SwinPatientClassifier 模型（M=1 张图像/样本）
  - 训练阶段应用阴道镜专用数据增强，验证/测试仅归一化
==============================================================================
"""

import os
import random
import numpy as np
from collections import defaultdict

import torch
from torch.utils.data import Dataset, DataLoader, WeightedRandomSampler

from PIL import Image
from torchvision import transforms
import torchvision.transforms.functional as TF

import config


# ============================================================================
# 1. 图像样本收集：遍历 Normal / Abnormal 文件夹，收集所有图像路径
# ============================================================================
def collect_image_samples(split_dir: str) -> list:
    """
    遍历 split_dir/Normal 和 split_dir/Abnormal，收集所有图像样本。

    Args:
        split_dir: 预划分子集路径（如 Splitdata/Train）

    Returns:
        samples: list of dict
            [{
                "image_path": "Train/Normal/AAA1_xxx.jpg",
                "label": 0 (Normal) or 1 (Abnormal),
                "category": "Normal" / "Abnormal",
            }, ...]
    """
    samples = []

    for category, label in config.CATEGORY_TO_LABEL.items():
        cat_dir = os.path.join(split_dir, category)
        if not os.path.isdir(cat_dir):
            print(f"[WARNING] 目录不存在，跳过: {cat_dir}")
            continue

        for fname in sorted(os.listdir(cat_dir)):
            if fname.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.tiff')):
                samples.append({
                    "image_path": os.path.join(cat_dir, fname),
                    "label":      label,
                    "category":   category,
                })

    # 统计类别分布
    label_counts = defaultdict(int)
    for s in samples:
        label_counts[s["label"]] += 1
    print(f"[INFO] 从 {split_dir} 共收集 {len(samples)} 张图像")
    print(f"[INFO] 标签分布: Normal(0)={label_counts[0]}, Abnormal(1)={label_counts[1]}")

    return samples


# ============================================================================
# 2. 数据增强定义
# ============================================================================
def build_train_transform(img_size=224):
    """
    训练阶段数据增强：
    - 温和的几何变换（模拟探头角度变化）
    - 保守的色彩抖动（不破坏醋酸白/Iodine染色等诊断关键特征）
    - ImageNet 归一化
    """
    return transforms.Compose([
        transforms.Resize((img_size, img_size)),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomVerticalFlip(p=0.3),
        transforms.RandomRotation(degrees=15),
        transforms.ColorJitter(
            brightness=0.15,
            contrast=0.15,
            saturation=0.1,
            hue=0.02,
        ),
        transforms.RandomAffine(
            degrees=10,
            translate=(0.05, 0.05),
            scale=(0.95, 1.05),
        ),
        transforms.ToTensor(),
        transforms.Normalize(mean=config.IMAGENET_MEAN, std=config.IMAGENET_STD),
    ])


def build_val_test_transform(img_size=224):
    """
    验证/测试阶段：仅 Resize + Normalize，不做数据增强。
    """
    return transforms.Compose([
        transforms.Resize((img_size, img_size)),
        transforms.ToTensor(),
        transforms.Normalize(mean=config.IMAGENET_MEAN, std=config.IMAGENET_STD),
    ])


# ============================================================================
# 3. 图像级 Dataset 类
# ============================================================================
class ColposcopyImageDataset(Dataset):
    """
    阴道镜图像级数据集。

    每个 __getitem__ 返回一个样本，包含：
      - images: Tensor, shape [max_images, 3, H, W]  (M=1 时即 [1, 3, H, W])
      - mask:   Tensor, shape [max_images], 全 True（无 padding）
      - label:  int, 0 或 1
      - image_path: str
      - num_images: int, 固定为 1
    """

    def __init__(self, samples: list = None, patient_samples: list = None,
                 transform=None, max_images=None):
        """
        Args:
            samples:         collect_image_samples() 的返回值
            patient_samples: 兼容旧接口，等同于 samples
            transform:       torchvision 变换 pipeline
            max_images:      每样本最大图像数（默认 1）
        """
        self.samples = samples if samples is not None else patient_samples
        self.transform = transform
        self.max_images = max_images or config.MAX_IMAGES_PER_PATIENT

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        sample = self.samples[idx]
        image_path = sample["image_path"]
        label = sample["label"]

        # ---- 加载并变换图像 ----
        try:
            img = Image.open(image_path).convert("RGB")
            if self.transform is not None:
                img = self.transform(img)
            else:
                img = transforms.ToTensor()(img)
        except Exception as e:
            print(f"[WARNING] 图像加载失败 {image_path}: {e}")
            img = torch.zeros(3, config.IMG_SIZE, config.IMG_SIZE)

        # 扩展为 [1, 3, H, W] 以兼容多图模型格式
        images = img.unsqueeze(0)  # [1, 3, H, W]

        # Mask: 全 True（无 padding）
        mask = torch.ones(1, dtype=torch.bool)

        return {
            "images":      images,       # [1, 3, H, W]
            "mask":        mask,         # [1]
            "label":       torch.tensor(label, dtype=torch.float32),
            "image_path":  image_path,
            "num_images":  1,
        }


# ============================================================================
# 4. 自定义 collate 函数 + DataLoader 构建
# ============================================================================
def image_collate_fn(batch: list) -> dict:
    """
    将多个图像样本拼接为一个 batch。
    batch 中每个元素来自 ColposcopyImageDataset.__getitem__。
    """
    images      = torch.stack([item["images"] for item in batch], dim=0)   # [B, M, 3, H, W]
    mask        = torch.stack([item["mask"] for item in batch], dim=0)     # [B, M]
    labels      = torch.stack([item["label"] for item in batch], dim=0)    # [B]
    image_paths = [item["image_path"] for item in batch]
    num_images  = [item["num_images"] for item in batch]

    return {
        "images":      images,
        "mask":        mask,
        "labels":      labels,
        "patient_ids": image_paths,   # 复用字段名以兼容模型接口
        "num_images":  num_images,
    }


def build_dataloaders(train_samples=None, val_samples=None, test_samples=None):
    """
    构建训练/验证/测试 DataLoader。

    从预划分的 Train / Validation / Test 目录直接读取。
    若传入 samples 列表（如 K 折交叉验证场景），则使用传入的列表。

    Returns:
        train_loader, val_loader, test_loader
    """
    train_transform = build_train_transform(config.IMG_SIZE)
    val_transform   = build_val_test_transform(config.IMG_SIZE)

    # 若未传入 samples，从预划分目录读取
    if train_samples is None:
        train_samples = collect_image_samples(config.TRAIN_DIR)
    if val_samples is None:
        val_samples = collect_image_samples(config.VAL_DIR)
    if test_samples is None:
        test_samples = collect_image_samples(config.TEST_DIR)

    train_dataset = ColposcopyImageDataset(
        samples=train_samples,
        transform=train_transform,
        max_images=config.MAX_IMAGES_PER_PATIENT,
    )
    val_dataset = ColposcopyImageDataset(
        samples=val_samples,
        transform=val_transform,
        max_images=config.MAX_IMAGES_PER_PATIENT,
    )
    test_dataset = ColposcopyImageDataset(
        samples=test_samples,
        transform=val_transform,
        max_images=config.MAX_IMAGES_PER_PATIENT,
    )

    # ---- 训练集：使用 WeightedRandomSampler 处理类别不平衡 ----
    train_labels = [s["label"] for s in train_samples]
    n_normal   = train_labels.count(0)
    n_abnormal = train_labels.count(1)

    # 为每个样本计算权重：类别样本数少的获得更高权重
    class_weights = {
        0: 1.0 / n_normal  if n_normal  > 0 else 0,
        1: 1.0 / n_abnormal if n_abnormal > 0 else 0,
    }
    sample_weights = [class_weights[lbl] for lbl in train_labels]
    sampler = WeightedRandomSampler(
        weights=sample_weights,
        num_samples=len(train_labels),
        replacement=True,
    )

    # ---- DataLoader ----
    train_loader = DataLoader(
        train_dataset,
        batch_size=config.BATCH_SIZE,
        sampler=sampler,
        collate_fn=image_collate_fn,
        num_workers=0,
        pin_memory=True,
        drop_last=True,
    )
    val_loader = DataLoader(
        val_dataset,
        batch_size=config.BATCH_SIZE,
        shuffle=False,
        collate_fn=image_collate_fn,
        num_workers=0,
        pin_memory=True,
        drop_last=False,
    )
    test_loader = DataLoader(
        test_dataset,
        batch_size=config.BATCH_SIZE,
        shuffle=False,
        collate_fn=image_collate_fn,
        num_workers=0,
        pin_memory=True,
        drop_last=False,
    )

    print(f"[INFO] DataLoader 构建完成:")
    print(f"       训练 batch 数: {len(train_loader)} (batch_size={config.BATCH_SIZE})")
    print(f"       验证 batch 数: {len(val_loader)}")
    print(f"       测试 batch 数: {len(test_loader)}")

    return train_loader, val_loader, test_loader


# ============================================================================
# 5. K 折交叉验证划分器
# ============================================================================
def build_kfold_dataloaders(train_samples, fold_idx, k=5):
    """
    对训练图像进行 K 折交叉验证划分（图像级随机划分）。

    将 train_samples 等分为 k 份，第 fold_idx 份作为验证集，
    其余合并为训练集。同时内部再按 8:2 切出一个内部测试集。

    Args:
        train_samples: collect_image_samples(config.TRAIN_DIR) 的返回值
        fold_idx:      当前折索引 (0-based)
        k:             折数

    Returns:
        train_loader, val_loader, test_loader
    """
    n = len(train_samples)
    indices = list(range(n))
    random.seed(config.RANDOM_SEED)
    random.shuffle(indices)

    fold_size = n // k
    val_start = fold_idx * fold_size
    val_end   = val_start + fold_size if fold_idx < k - 1 else n

    val_indices   = indices[val_start:val_end]
    train_indices = indices[:val_start] + indices[val_end:]

    train_fold = [train_samples[i] for i in train_indices]
    val_fold   = [train_samples[i] for i in val_indices]

    # 从 train_fold 再分出 20% 作为内部测试
    random.shuffle(train_fold)
    split = int(len(train_fold) * 0.8)
    train_split = train_fold[:split]
    test_split  = train_fold[split:]

    return build_dataloaders(
        train_samples=train_split,
        val_samples=val_fold,
        test_samples=test_split,
    )


# ============================================================================
# 兼容旧接口 — 供 evaluate.py 使用
# ============================================================================
# 保留旧函数名以兼容 evaluate.py 中的 import
ColposcopyPatientDataset = ColposcopyImageDataset
patient_collate_fn = image_collate_fn


def split_patients(samples, train_ratio=0.7, val_ratio=0.2, test_ratio=0.1, seed=42):
    """
    兼容旧接口：对样本列表进行随机划分。
    用于 evaluate.py 的独立测试集划分。
    """
    random.seed(seed)
    shuffled = samples[:]
    random.shuffle(shuffled)

    n = len(shuffled)
    train_end = int(n * train_ratio)
    val_end   = int(n * (train_ratio + val_ratio))

    train_samples = shuffled[:train_end]
    val_samples   = shuffled[train_end:val_end]
    test_samples  = shuffled[val_end:]

    print(f"[INFO] 数据集划分: 训练={len(train_samples)}, 验证={len(val_samples)}, 测试={len(test_samples)}")
    return train_samples, val_samples, test_samples


# 保留旧函数名以兼容 train.py 中的 import
def collect_patient_samples(data_root: str = None) -> list:
    """
    兼容旧接口：返回训练集所有图像样本。
    用于 train.py 中的 K 折交叉验证。

    Args:
        data_root: 已弃用，改用 config.TRAIN_DIR

    Returns:
        samples: list of dict (同 collect_image_samples 格式)
    """
    return collect_image_samples(config.TRAIN_DIR)


# ============================================================================
# 快速自检
# ============================================================================
if __name__ == "__main__":
    print("=" * 70)
    print("数据集模块自检")
    print("=" * 70)

    # 测试从各预划分目录读取
    train_s = collect_image_samples(config.TRAIN_DIR)
    val_s   = collect_image_samples(config.VAL_DIR)
    test_s  = collect_image_samples(config.TEST_DIR)
    train_ld, val_ld, test_ld = build_dataloaders(train_s, val_s, test_s)

    # 取一个 batch 验证形状
    batch = next(iter(train_ld))
    print(f"\n[CHECK] 一个 batch 的 tensor 形状:")
    print(f"  images: {batch['images'].shape}   # [B, M, C, H, W]")
    print(f"  mask:   {batch['mask'].shape}     # [B, M]")
    print(f"  labels: {batch['labels'].shape}   # [B]")
    print(f"  labels: {batch['labels']}")
    print(f"  sample_paths: {batch['patient_ids'][:3]}...")
    print(f"  num_images: {batch['num_images'][:5]}...")
    print(f"\n[CHECK] 所有自检通过！")
