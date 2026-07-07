"""
==============================================================================
IARCImageBankColpo 阴道镜筛查模型 — 完整训练脚本
==============================================================================
训练流程：
  1. 数据集加载 & 患者级划分
  2. 模型构建（Swin + 多图融合 + 分类头）
  3. 损失函数 (BCEWithLogitsLoss + 类别权重)
  4. 优化器 (AdamW + 差异化学习率)
  5. 学习率调度 (CosineAnnealing + Warmup)
  6. 正则化 (Dropout + Weight Decay + Early Stopping + 梯度裁剪)
  7. 混合精度训练 (AMP)
  8. 训练/验证循环 + TensorBoard 日志
==============================================================================
"""

import os
import sys
import time
import math
import json
import copy
from collections import defaultdict

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.tensorboard import SummaryWriter
from torch.amp import GradScaler, autocast
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, confusion_matrix, classification_report,
)

import config
from dataset import (
    collect_patient_samples,
    build_dataloaders,
)
from model import build_model


# ============================================================================
# 1. 损失函数
# ============================================================================
def build_criterion(device: torch.device = None):
    """
    构建带类别权重的 BCEWithLogitsLoss。

    pos_weight 用于放大正类（Abnormal）的损失贡献：
      pos_weight = num_negatives / num_positives

    当 Normal ≈ Abnormal 时，pos_weight ≈ 1.0。
    如需提高灵敏度（宁可多召回异常），可手动调高 pos_weight。
    """
    pos_weight = torch.tensor([config.POS_WEIGHT])
    if device is not None:
        pos_weight = pos_weight.to(device)
    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    return criterion


# ============================================================================
# 2. 优化器
# ============================================================================
def build_optimizer(model: nn.Module):
    """
    AdamW 优化器，支持差异化学习率：
      - 骨干网络 (backbone): 基学习率 × BACKBONE_LR_FACTOR
      - 融合模块 + 分类头: 基学习率
    """
    backbone_params = []
    other_params = []

    for name, param in model.named_parameters():
        if not param.requires_grad:
            continue
        if name.startswith("backbone."):
            backbone_params.append(param)
        else:
            other_params.append(param)

    param_groups = [
        {"params": other_params,   "lr": config.LEARNING_RATE},
        {"params": backbone_params, "lr": config.LEARNING_RATE * config.BACKBONE_LR_FACTOR},
    ]

    optimizer = optim.AdamW(
        param_groups,
        betas=config.ADAM_BETAS,
        eps=config.ADAM_EPS,
        weight_decay=config.WEIGHT_DECAY,
    )

    print(f"[INFO] 优化器: AdamW")
    print(f"       骨干学习率:  {config.LEARNING_RATE * config.BACKBONE_LR_FACTOR:.2e}")
    print(f"       融合+分类头学习率: {config.LEARNING_RATE:.2e}")
    print(f"       权重衰减:    {config.WEIGHT_DECAY}")

    return optimizer


# ============================================================================
# 3. 学习率调度器 (CosineAnnealing + Linear Warmup)
# ============================================================================
class WarmupCosineScheduler:
    """
    Linear Warmup → Cosine Annealing 学习率调度器。

    前 warmup_epochs 轮：lr 从 0 线性增加到 base_lr
    后续：按余弦曲线从 base_lr 衰减到 min_lr
    """

    def __init__(self, optimizer, warmup_epochs, total_epochs, min_lr=1e-7):
        self.optimizer = optimizer
        self.warmup_epochs = warmup_epochs
        self.total_epochs = total_epochs
        self.min_lr = min_lr
        self.base_lrs = [group["lr"] for group in optimizer.param_groups]
        self.current_epoch = 0

    def step(self):
        self.current_epoch += 1
        lr = self._get_lr(self.current_epoch)

        for i, param_group in enumerate(self.optimizer.param_groups):
            param_group["lr"] = lr * (self.base_lrs[i] / self.base_lrs[0])

    def _get_lr(self, epoch):
        if epoch <= self.warmup_epochs:
            # Linear warmup
            return self.base_lrs[0] * epoch / max(1, self.warmup_epochs)
        else:
            # Cosine annealing
            progress = (epoch - self.warmup_epochs) / max(1, self.total_epochs - self.warmup_epochs)
            cosine_decay = 0.5 * (1.0 + math.cos(math.pi * progress))
            return self.min_lr + (self.base_lrs[0] - self.min_lr) * cosine_decay

    def get_last_lr(self):
        return [group["lr"] for group in self.optimizer.param_groups]


# ============================================================================
# 4. 早停 (Early Stopping)
# ============================================================================
class EarlyStopping:
    """
    基于验证集 AUC 的早停策略。

    若连续 patience 轮验证 AUC 没有提升超过 min_delta，则停止训练。
    """

    def __init__(self, patience=15, min_delta=0.001, verbose=True):
        self.patience = patience
        self.min_delta = min_delta
        self.verbose = verbose
        self.counter = 0
        self.best_score = None
        self.best_epoch = 0
        self.should_stop = False

    def __call__(self, val_auc: float, epoch: int) -> bool:
        if self.best_score is None:
            self.best_score = val_auc
            self.best_epoch = epoch
            return False  # 继续训练

        if val_auc <= self.best_score + self.min_delta:
            self.counter += 1
            if self.verbose:
                print(f"  [EarlyStopping] 未提升，counter = {self.counter}/{self.patience}")
            if self.counter >= self.patience:
                self.should_stop = True
                print(f"  [EarlyStopping] 触发早停！最佳 AUC={self.best_score:.4f} @ epoch {self.best_epoch}")
        else:
            self.best_score = val_auc
            self.best_epoch = epoch
            self.counter = 0
            if self.verbose:
                print(f"  [EarlyStopping] AUC 提升至 {val_auc:.4f}")

        return self.should_stop


# ============================================================================
# 5. 评估函数
# ============================================================================
@torch.no_grad()
def evaluate(model, dataloader, criterion, device):
    """
    在验证/测试集上评估模型。

    Returns:
        metrics: dict — 包含 loss, accuracy, precision, recall, f1, auc, specificity, sensitivity
        all_preds:  np.ndarray — 所有预测概率
        all_labels: np.ndarray — 所有真实标签
    """
    model.eval()

    total_loss = 0.0
    all_logits = []
    all_labels = []

    for batch in dataloader:
        images = batch["images"].to(device)      # [B, M, C, H, W]
        mask   = batch["mask"].to(device)         # [B, M]
        labels = batch["labels"].to(device)       # [B]

        # 前向传播
        logits, _ = model(images, mask)           # [B, 1]

        # 计算损失
        loss = criterion(logits.squeeze(-1), labels)
        total_loss += loss.item() * images.size(0)

        all_logits.append(logits.squeeze(-1).cpu())
        all_labels.append(labels.cpu())

    # ---- 汇总 ----
    all_logits  = torch.cat(all_logits).numpy()
    all_labels  = torch.cat(all_labels).numpy()
    all_probs   = 1.0 / (1.0 + np.exp(-all_logits))  # sigmoid
    all_preds   = (all_probs >= config.CLASSIFICATION_THRESHOLD).astype(int)

    avg_loss = total_loss / len(dataloader.dataset)

    # ---- 计算指标 ----
    metrics = {
        "loss": avg_loss,
        "accuracy":  accuracy_score(all_labels, all_preds),
        "precision": precision_score(all_labels, all_preds, zero_division=0),
        "recall":    recall_score(all_labels, all_preds, zero_division=0),
        "f1":        f1_score(all_labels, all_preds, zero_division=0),
        "sensitivity": recall_score(all_labels, all_preds, zero_division=0),  # 同 recall
    }

    # Specificity = TN / (TN + FP)
    cm = confusion_matrix(all_labels, all_preds)
    if cm.shape == (2, 2):
        tn, fp, fn, tp = cm.ravel()
        metrics["specificity"] = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    else:
        # 处理只有单类的情况
        metrics["specificity"] = 0.0 if 0 not in all_labels else 1.0

    # AUC-ROC
    if len(np.unique(all_labels)) > 1:
        metrics["auc"] = roc_auc_score(all_labels, all_probs)
    else:
        metrics["auc"] = 0.5  # 不可计算时返回随机水平

    return metrics, all_probs, all_labels


# ============================================================================
# 6. 训练循环
# ============================================================================
def train_one_epoch(model, dataloader, criterion, optimizer, scheduler, scaler, device, epoch, writer):
    """
    单轮训练。
    """
    model.train()
    total_loss = 0.0
    num_samples = 0

    for batch_idx, batch in enumerate(dataloader):
        images = batch["images"].to(device)
        mask   = batch["mask"].to(device)
        labels = batch["labels"].to(device)

        # ---- 前向传播 ----
        optimizer.zero_grad()

        if config.USE_AMP and scaler is not None:
            with autocast('cuda'):
                logits, _ = model(images, mask)
                loss = criterion(logits.squeeze(-1), labels)
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), config.GRAD_CLIP_NORM)
            scaler.step(optimizer)
            scaler.update()
        else:
            logits, _ = model(images, mask)
            loss = criterion(logits.squeeze(-1), labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), config.GRAD_CLIP_NORM)
            optimizer.step()

        total_loss += loss.item() * images.size(0)
        num_samples += images.size(0)

        # 日志
        if batch_idx % config.LOG_INTERVAL == 0:
            print(f"  Epoch {epoch:3d} | Batch {batch_idx:3d}/{len(dataloader):3d} | "
                  f"Loss: {loss.item():.4f} | LR: {optimizer.param_groups[0]['lr']:.2e}")

    avg_loss = total_loss / num_samples

    # TensorBoard 记录
    global_step = epoch * len(dataloader)
    writer.add_scalar("Train/Loss", avg_loss, epoch)
    writer.add_scalar("Train/LR", optimizer.param_groups[0]["lr"], epoch)

    return avg_loss


# ============================================================================
# 7. 主训练函数
# ============================================================================
def train(
    resume_from: str = None,
    device_id: int = 0,
):
    """
    完整训练流程。

    Args:
        resume_from: 断点续训的 checkpoint 路径（None 表示从头训练）
        device_id:   GPU 设备 ID
    """
    # ---- 设备 ----
    device = torch.device(f"cuda:{device_id}" if torch.cuda.is_available() else "cpu")
    print(f"[INFO] 使用设备: {device}")

    # ---- 数据 ----
    print("\n" + "=" * 70)
    print("第 1 步: 加载数据集")
    print("=" * 70)
    # 直接从预划分的 Train / Validation / Test 目录读取
    train_loader, val_loader, test_loader = build_dataloaders()
    train_samples = train_loader.dataset.samples
    val_samples   = val_loader.dataset.samples
    test_samples  = test_loader.dataset.samples

    # ---- 模型 ----
    print("\n" + "=" * 70)
    print("第 2 步: 构建模型")
    print("=" * 70)
    model = build_model(device=device)

    # ---- 损失函数 & 优化器 & 调度器 ----
    print("\n" + "=" * 70)
    print("第 3 步: 配置训练组件")
    print("=" * 70)
    criterion = build_criterion(device=device)
    optimizer = build_optimizer(model)
    scheduler = WarmupCosineScheduler(
        optimizer,
        warmup_epochs=config.WARMUP_EPOCHS,
        total_epochs=config.NUM_EPOCHS,
        min_lr=config.MIN_LR,
    )
    early_stopping = EarlyStopping(
        patience=config.EARLY_STOPPING_PATIENCE,
        min_delta=config.EARLY_STOPPING_MIN_DELTA,
    )
    scaler = GradScaler('cuda') if config.USE_AMP and device.type == "cuda" else None

    # ---- TensorBoard ----
    log_dir = os.path.join(config.LOG_DIR, config.RUN_TIMESTAMP)
    writer = SummaryWriter(log_dir=log_dir)
    print(f"[INFO] TensorBoard 日志: {log_dir}")

    # ---- 断点续训 ----
    start_epoch = 0
    best_val_auc = 0.0
    best_model_state = None  # 仅在内存中保存最佳参数，训练全部结束后再写入磁盘
    best_epoch = 0
    best_val_metrics = None
    if resume_from and os.path.exists(resume_from):
        print(f"[INFO] 从断点恢复: {resume_from}")
        checkpoint = torch.load(resume_from, map_location=device)
        model.load_state_dict(checkpoint["model_state_dict"])
        optimizer.load_state_dict(checkpoint["optimizer_state_dict"])
        start_epoch = checkpoint["epoch"] + 1
        best_val_auc = checkpoint.get("best_val_auc", 0.0)
        best_model_state = copy.deepcopy(model.state_dict())
        best_epoch = checkpoint.get("epoch", 0)

    # ---- 训练循环 ----
    print("\n" + "=" * 70)
    print("第 4 步: 开始训练")
    print("=" * 70)
    print(f"总轮次: {config.NUM_EPOCHS} | Warmup: {config.WARMUP_EPOCHS} epochs | "
          f"早停耐心值: {config.EARLY_STOPPING_PATIENCE}")
    print(f"训练样本: {len(train_samples)} 患者 | 验证样本: {len(val_samples)} 患者 | "
          f"测试样本: {len(test_samples)} 患者\n")

    train_history = defaultdict(list)
    val_history = defaultdict(list)

    for epoch in range(start_epoch, config.NUM_EPOCHS):
        epoch_start = time.time()

        # ---- 训练 ----
        train_loss = train_one_epoch(
            model, train_loader, criterion, optimizer,
            scheduler, scaler, device, epoch, writer,
        )
        train_history["loss"].append(train_loss)

        # ---- 验证 ----
        val_metrics, _, _ = evaluate(model, val_loader, criterion, device)
        for k, v in val_metrics.items():
            val_history[k].append(v)

        # 学习率调整
        scheduler.step()

        # ---- 打印 ----
        epoch_time = time.time() - epoch_start
        print(f"\n  === Epoch {epoch:3d} 总结 (耗时 {epoch_time:.1f}s) ===")
        print(f"  Train Loss: {train_loss:.4f}")
        print(f"  Val   Loss: {val_metrics['loss']:.4f} | Acc: {val_metrics['accuracy']:.4f} | "
              f"Prec: {val_metrics['precision']:.4f} | Rec: {val_metrics['recall']:.4f} | "
              f"F1: {val_metrics['f1']:.4f}")
        print(f"  Val   AUC:  {val_metrics['auc']:.4f} | "
              f"Sens: {val_metrics['sensitivity']:.4f} | Spec: {val_metrics['specificity']:.4f}")

        # TensorBoard 验证指标
        for k, v in val_metrics.items():
            writer.add_scalar(f"Val/{k}", v, epoch)

        # ---- 更新最佳模型（仅保存在内存中） ----
        current_val_auc = val_metrics["auc"]
        if current_val_auc > best_val_auc:
            best_val_auc = current_val_auc
            best_epoch = epoch
            best_val_metrics = val_metrics
            best_model_state = copy.deepcopy(model.state_dict())
            print(f"  [INFO] 最佳 AUC 提升至 {best_val_auc:.4f} @ epoch {best_epoch}（仅记录，训练结束后统一保存）")

        # ---- 早停检查 ----
        if early_stopping(current_val_auc, epoch):
            print(f"\n[INFO] 早停触发，训练在第 {epoch} 轮结束。")
            break

    # ---- 训练结束，保存唯一的最佳模型 ----
    print("\n" + "=" * 70)
    print("第 5 步: 保存最佳模型")
    print("=" * 70)

    if best_model_state is not None:
        # 将最佳参数加载回模型
        model.load_state_dict(best_model_state)

        # 过滤掉不可序列化的对象（模块、函数等）
        def _is_serializable(v):
            from types import ModuleType, FunctionType
            return not isinstance(v, (ModuleType, FunctionType))

        # 带时间戳的完整 checkpoint
        checkpoint_path = os.path.join(
            config.CHECKPOINT_DIR,
            f"best_model_{config.RUN_TIMESTAMP}.pth",
        )
        torch.save({
            "epoch":                best_epoch,
            "model_state_dict":     best_model_state,
            "optimizer_state_dict": optimizer.state_dict(),
            "best_val_auc":         best_val_auc,
            "val_metrics":          best_val_metrics,
            "config":               {k: v for k, v in config.__dict__.items()
                                     if not k.startswith("__")
                                     and _is_serializable(v)},
        }, checkpoint_path)
        print(f"[INFO] 完整 checkpoint 已保存: {checkpoint_path}")

        # 通用命名的轻量副本（方便推理时直接加载）
        best_path = os.path.join(config.CHECKPOINT_DIR, "best_model.pth")
        torch.save({
            "model_state_dict": best_model_state,
            "val_metrics":      best_val_metrics,
            "config_summary":   {
                "swin_variant":  config.SWIN_VARIANT,
                "fusion_method": config.FUSION_METHOD,
                "img_size":      config.IMG_SIZE,
                "best_val_auc":  best_val_auc,
                "best_epoch":    best_epoch,
            },
        }, best_path)
        print(f"[INFO] 推理用模型已保存: {best_path}")
        print(f"[INFO] 最佳 AUC = {best_val_auc:.4f} @ epoch {best_epoch}")
    else:
        print("[WARNING] 未找到最佳模型状态，将使用最终轮模型参数。")

    # ---- 最终测试集评估 ----
    print("\n" + "=" * 70)
    print("第 6 步: 测试集最终评估")
    print("=" * 70)
    # 此时 model 已经是最佳参数（上面 load_state_dict 过了）

    test_metrics, test_probs, test_labels = evaluate(model, test_loader, criterion, device)

    print(f"\n  ========== 测试集结果 ==========")
    print(f"  Accuracy:    {test_metrics['accuracy']:.4f}")
    print(f"  Precision:   {test_metrics['precision']:.4f}")
    print(f"  Recall:      {test_metrics['recall']:.4f}")
    print(f"  Sensitivity: {test_metrics['sensitivity']:.4f}")
    print(f"  Specificity: {test_metrics['specificity']:.4f}")
    print(f"  F1-Score:    {test_metrics['f1']:.4f}")
    print(f"  AUC-ROC:     {test_metrics['auc']:.4f}")
    print(f"  Loss:        {test_metrics['loss']:.4f}")
    print(f"  ==================================")

    # ---- 混淆矩阵 ----
    test_preds = (test_probs >= config.CLASSIFICATION_THRESHOLD).astype(int)
    cm = confusion_matrix(test_labels, test_preds)
    print(f"\n  混淆矩阵:")
    print(f"                预测 Normal  预测 Abnormal")
    print(f"  实际 Normal      {cm[0, 0] if cm.shape == (2,2) else 'N/A':>6}        {cm[0, 1] if cm.shape == (2,2) else 'N/A':>8}")
    print(f"  实际 Abnormal    {cm[1, 0] if cm.shape == (2,2) else 'N/A':>6}        {cm[1, 1] if cm.shape == (2,2) else 'N/A':>8}")

    # ---- 保存结果 ----
    results = {
        "test_metrics": {k: float(v) if isinstance(v, (np.floating, np.integer)) else v
                         for k, v in test_metrics.items()},
        "confusion_matrix": cm.tolist(),
        "config": {
            "swin_variant": config.SWIN_VARIANT,
            "fusion_method": config.FUSION_METHOD,
            "img_size": config.IMG_SIZE,
            "batch_size": config.BATCH_SIZE,
            "learning_rate": config.LEARNING_RATE,
            "num_epochs": config.NUM_EPOCHS,
            "dropout": config.CLASSIFIER_DROPOUT,
        },
        "train_samples": len(train_samples),
        "val_samples": len(val_samples),
        "test_samples": len(test_samples),
    }

    results_path = os.path.join(config.RESULT_DIR, f"results_{config.RUN_TIMESTAMP}.json")
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\n[INFO] 结果已保存: {results_path}")

    # ---- 关闭 ----
    writer.close()
    print(f"\n[INFO] 训练完成！TensorBoard 日志: {log_dir}")

    return model, test_metrics


# ============================================================================
# 8. 5 折患者级交叉验证
# ============================================================================
def run_kfold_cross_validation(k: int = 5, device_id: int = 0):
    """
    执行 K 折患者级交叉验证。

    每折独立训练一个模型，最终汇总各折的验证集指标。
    这是小样本（200 例）医学影像评估的金标准做法。
    """
    device = torch.device(f"cuda:{device_id}" if torch.cuda.is_available() else "cpu")
    print(f"[INFO] K={k} 折交叉验证 | 设备: {device}")

    all_samples = collect_patient_samples()  # 从 config.TRAIN_DIR 读取训练集图像

    # 按患者 ID 洗牌
    import random
    random.seed(config.RANDOM_SEED)
    np.random.seed(config.RANDOM_SEED)
    random.shuffle(all_samples)

    n = len(all_samples)
    fold_size = n // k

    fold_results = []

    for fold in range(k):
        print(f"\n{'='*70}")
        print(f"第 {fold+1}/{k} 折交叉验证")
        print(f"{'='*70}")

        # 划分当前折
        val_start = fold * fold_size
        val_end   = val_start + fold_size if fold < k - 1 else n

        val_samples   = all_samples[val_start:val_end]
        train_samples = all_samples[:val_start] + all_samples[val_end:]

        # 从训练集中划分内部测试集
        random.shuffle(train_samples)
        split_idx = int(len(train_samples) * 0.85)
        train_fold = train_samples[:split_idx]
        test_fold  = train_samples[split_idx:]

        print(f"  训练: {len(train_fold)} | 验证: {len(val_samples)} | 测试: {len(test_fold)}")

        # DataLoader
        train_loader, val_loader, test_loader = build_dataloaders(
            train_fold, val_samples, test_fold,
        )

        # 模型
        model = build_model(device=device)
        criterion = build_criterion(device=device)
        optimizer = build_optimizer(model)
        scheduler = WarmupCosineScheduler(
            optimizer,
            warmup_epochs=config.WARMUP_EPOCHS,
            total_epochs=config.NUM_EPOCHS,
            min_lr=config.MIN_LR,
        )
        early_stopping = EarlyStopping(
            patience=config.EARLY_STOPPING_PATIENCE,
            min_delta=config.EARLY_STOPPING_MIN_DELTA,
        )
        scaler = GradScaler('cuda') if config.USE_AMP and device.type == "cuda" else None

        best_val_auc = 0.0
        best_state = None

        # 训练当前折
        for epoch in range(config.NUM_EPOCHS):
            train_loss = train_one_epoch(
                model, train_loader, criterion, optimizer,
                scheduler, scaler, device, epoch, SummaryWriter(os.path.join(
                    config.LOG_DIR, f"fold{fold}_{config.RUN_TIMESTAMP}"
                )),
            )
            val_metrics, _, _ = evaluate(model, val_loader, criterion, device)
            scheduler.step()

            if val_metrics["auc"] > best_val_auc:
                best_val_auc = val_metrics["auc"]
                best_state = copy.deepcopy(model.state_dict())

            if fold == 0 and epoch % 10 == 0:  # 仅第一折详细打印
                print(f"  Fold {fold+1} Epoch {epoch:3d} | Val AUC: {val_metrics['auc']:.4f} | "
                      f"Val F1: {val_metrics['f1']:.4f}")

            if early_stopping(val_metrics["auc"], epoch):
                break

        # 加载最佳模型并评估
        if best_state:
            model.load_state_dict(best_state)
        test_metrics, _, _ = evaluate(model, test_loader, criterion, device)

        fold_results.append({
            "fold": fold + 1,
            "best_val_auc": float(best_val_auc),
            "test_metrics": {k: float(v) if isinstance(v, (np.floating, np.integer)) else v
                             for k, v in test_metrics.items()},
        })
        print(f"  Fold {fold+1} 完成: Val AUC={best_val_auc:.4f}, "
              f"Test AUC={test_metrics['auc']:.4f}, Test F1={test_metrics['f1']:.4f}")

    # ---- 汇总各折结果 ----
    print(f"\n{'='*70}")
    print(f"K={k} 折交叉验证汇总")
    print(f"{'='*70}")

    metric_names = ["accuracy", "precision", "recall", "f1", "auc", "sensitivity", "specificity"]
    for metric in metric_names:
        values = [fr["test_metrics"][metric] for fr in fold_results if metric in fr["test_metrics"]]
        if values:
            print(f"  {metric:15s}: {np.mean(values):.4f} ± {np.std(values):.4f}")

    # 保存交叉验证结果
    cv_results_path = os.path.join(config.RESULT_DIR, f"kfold_results_{config.RUN_TIMESTAMP}.json")
    with open(cv_results_path, "w", encoding="utf-8") as f:
        json.dump(fold_results, f, indent=2, ensure_ascii=False)
    print(f"\n[INFO] 交叉验证结果已保存: {cv_results_path}")

    return fold_results



# ============================================================================
# 入口
# ============================================================================
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="阴道镜宫颈癌筛查模型训练")
    parser.add_argument("--mode", type=str, default="train",
                        choices=["train", "kfold"],
                        help="运行模式: train (标准训练) / kfold (K折交叉验证)")
    parser.add_argument("--resume", type=str, default=None,
                        help="断点续训的 checkpoint 路径")
    parser.add_argument("--device", type=int, default=0,
                        help="GPU 设备 ID")
    parser.add_argument("--k", type=int, default=5,
                        help="K 折交叉验证的折数")
    args = parser.parse_args()

    if args.mode == "train":
        train(resume_from=args.resume, device_id=args.device)
    elif args.mode == "kfold":
        run_kfold_cross_validation(k=args.k, device_id=args.device)
