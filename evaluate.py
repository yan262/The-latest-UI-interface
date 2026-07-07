"""
==============================================================================
IARCImageBankColpo 阴道镜筛查模型 — 完整评估脚本
==============================================================================
评估指标（医学筛查专用，不能仅用准确率）：
  - 精确率 (Precision / PPV)
  - 召回率 (Recall / Sensitivity / 灵敏度)
  - F1-Score
  - AUC-ROC (曲线下面积)
  - 特异性 (Specificity)
  - 灵敏度 (Sensitivity, = Recall)
  - 混淆矩阵（可视化 & 数值）

同时支持：
  - ROC 曲线绘制
  - 临床可解释性分析（注意力权重可视化）
==============================================================================
"""

import os
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")  # 非交互式后端，避免 GUI 依赖
import matplotlib.pyplot as plt

import torch
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, roc_curve, confusion_matrix, classification_report,
    average_precision_score,
)
from torch.utils.data import DataLoader

import config
from dataset import (
    collect_image_samples,
    ColposcopyPatientDataset,
    build_val_test_transform,
    image_collate_fn,
)
from model import build_model


# ============================================================================
# 1. 混淆矩阵绘制
# ============================================================================
def plot_confusion_matrix(
    cm: np.ndarray,
    class_names: list = None,
    save_path: str = None,
    title: str = "Confusion Matrix — Cervical Cancer Screening",
):
    """
    绘制并保存混淆矩阵图。

    Args:
        cm:          混淆矩阵 np.array [[TN, FP], [FN, TP]]
        class_names: 类别名称列表
        save_path:   保存路径
        title:       图标题
    """
    if class_names is None:
        class_names = ["Normal", "Abnormal"]

    fig, ax = plt.subplots(figsize=(6, 5))
    im = ax.imshow(cm, interpolation="nearest", cmap=plt.cm.Blues)
    ax.figure.colorbar(im, ax=ax)

    ax.set(
        xticks=np.arange(cm.shape[1]),
        yticks=np.arange(cm.shape[0]),
        xticklabels=class_names,
        yticklabels=class_names,
        ylabel="True Label (Ground Truth)",
        xlabel=f"Predicted Label\n({title})",
        title=title,
    )

    # 旋转 x 轴标签
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor")

    # 在每个格子标注数值和百分比
    total = cm.sum()
    fmt = "d"
    thresh = cm.max() / 2.0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            percentage = cm[i, j] / total * 100 if total > 0 else 0
            text = f"{cm[i, j]}\n({percentage:.1f}%)"
            ax.text(
                j, i, text,
                ha="center", va="center",
                color="white" if cm[i, j] > thresh else "black",
                fontsize=12, fontweight="bold",
            )

    # 标注临床含义
    if cm.shape == (2, 2):
        tn, fp, fn, tp = cm.ravel()
        sensitivity = tp / (tp + fn) if (tp + fn) > 0 else 0
        specificity = tn / (tn + fp) if (tn + fp) > 0 else 0
        ppv = tp / (tp + fp) if (tp + fp) > 0 else 0
        npv = tn / (tn + fn) if (tn + fn) > 0 else 0

        info_text = (
            f"Sensitivity (Recall): {sensitivity:.3f}\n"
            f"Specificity:          {specificity:.3f}\n"
            f"PPV (Precision):      {ppv:.3f}\n"
            f"NPV:                  {npv:.3f}"
        )
        ax.text(
            0.5, -0.25, info_text,
            transform=ax.transAxes,
            ha="center", va="top",
            fontsize=10,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="wheat", alpha=0.8),
        )

    fig.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight")
        print(f"[INFO] 混淆矩阵已保存: {save_path}")

    plt.close(fig)
    return fig


# ============================================================================
# 2. ROC 曲线绘制
# ============================================================================
def plot_roc_curve(
    labels: np.ndarray,
    probs: np.ndarray,
    save_path: str = None,
    title: str = "ROC Curve — Cervical Cancer Screening",
):
    """
    绘制 ROC 曲线并标注 AUC 值。

    Args:
        labels:    真实标签 (0/1)
        probs:     预测概率 [0, 1]
        save_path: 保存路径
        title:     图标题
    """
    if len(np.unique(labels)) < 2:
        print("[WARNING] 只有单一类别，无法绘制 ROC 曲线")
        return None

    fpr, tpr, thresholds = roc_curve(labels, probs)
    auc = roc_auc_score(labels, probs)

    fig, ax = plt.subplots(figsize=(7, 6))

    ax.plot(fpr, tpr, color="darkorange", lw=2.5,
            label=f"ROC Curve (AUC = {auc:.4f})")
    ax.plot([0, 1], [0, 1], color="navy", lw=2, linestyle="--",
            label="Random Classifier (AUC = 0.5)")

    ax.set_xlim([0.0, 1.0])
    ax.set_ylim([0.0, 1.05])
    ax.set_xlabel("False Positive Rate (1 - Specificity)", fontsize=12)
    ax.set_ylabel("True Positive Rate (Sensitivity)", fontsize=12)
    ax.set_title(title, fontsize=14)
    ax.legend(loc="lower right", fontsize=11)
    ax.grid(alpha=0.3)

    # 标注最佳阈值点（约登指数最大处）
    youden_idx = np.argmax(tpr - fpr)
    ax.scatter(fpr[youden_idx], tpr[youden_idx], color="red", s=80, zorder=5,
               label=f"Best Threshold = {thresholds[youden_idx]:.3f}")
    ax.legend(loc="lower right", fontsize=11)

    fig.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight")
        print(f"[INFO] ROC 曲线已保存: {save_path}")

    plt.close(fig)
    return fig, auc


# ============================================================================
# 3. 指标汇总表格
# ============================================================================
def print_metrics_table(metrics: dict, title: str = "Evaluation Metrics"):
    """
    格式化打印医学筛查指标表格。
    """
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")
    print(f"  {'指标':<20s} {'数值':>10s}  {'临床含义':<30s}")
    print(f"  {'-'*60}")

    rows = [
        ("Accuracy",     metrics.get("accuracy", 0),     "整体分类正确率"),
        ("Precision",    metrics.get("precision", 0),    "阳性预测值 (PPV)"),
        ("Recall",       metrics.get("recall", 0),       "灵敏度/检出率"),
        ("Sensitivity",  metrics.get("sensitivity", 0),  "真阳性率 (TPR)"),
        ("Specificity",  metrics.get("specificity", 0),  "真阴性率 (TNR)"),
        ("F1-Score",     metrics.get("f1", 0),           "精确率与召回率调和均值"),
        ("AUC-ROC",      metrics.get("auc", 0),          "模型整体判别能力"),
        ("Loss",         metrics.get("loss", 0),         "二分类交叉熵损失"),
    ]

    for name, value, meaning in rows:
        print(f"  {name:<20s} {value:10.4f}  {meaning:<30s}")

    print(f"{'='*60}\n")


# ============================================================================
# 4. 临床报告生成
# ============================================================================
def generate_clinical_report(
    labels: np.ndarray,
    probs: np.ndarray,
    patient_ids: list = None,
    save_path: str = None,
):
    """
    生成面向临床医生的结构化评估报告，
    包含：
      - 各患者预测详情（概率 + 二分类结果）
      - 假阴性（漏检）清单（临床上最关注）
      - 假阳性清单
      - 指标摘要

    Args:
        labels:      真实标签
        probs:       预测概率
        patient_ids: 患者 ID 列表
        save_path:   报告保存路径（.txt）
    """
    preds = (probs >= config.CLASSIFICATION_THRESHOLD).astype(int)
    if patient_ids is None:
        patient_ids = [f"Patient_{i:04d}" for i in range(len(labels))]

    # 分类每个患者的预测结果
    tp_list, tn_list, fp_list, fn_list = [], [], [], []
    for i, (pid, lbl, prob, pred) in enumerate(zip(patient_ids, labels, probs, preds)):
        record = (pid, lbl, prob, pred)
        if lbl == 1 and pred == 1:
            tp_list.append(record)
        elif lbl == 0 and pred == 0:
            tn_list.append(record)
        elif lbl == 0 and pred == 1:
            fp_list.append(record)
        elif lbl == 1 and pred == 0:
            fn_list.append(record)

    lines = []
    lines.append("=" * 70)
    lines.append("IARCImageBankColpo 阴道镜宫颈病变筛查 — 临床评估报告")
    lines.append("=" * 70)
    lines.append(f"\n总样本数: {len(labels)}")
    lines.append(f"正常 (Normal):   {int(np.sum(labels == 0))} 例")
    lines.append(f"异常 (Abnormal): {int(np.sum(labels == 1))} 例")

    # 核心临床指标
    cm_ = confusion_matrix(labels, preds)
    if cm_.shape == (2, 2):
        tn_, fp_, fn_, tp_ = cm_.ravel()
        sens = tp_ / (tp_ + fn_) if (tp_ + fn_) > 0 else 0
        spec = tn_ / (tn_ + fp_) if (tn_ + fp_) > 0 else 0
        ppv  = tp_ / (tp_ + fp_) if (tp_ + fp_) > 0 else 0
        npv  = tn_ / (tn_ + fn_) if (tn_ + fn_) > 0 else 0
        auc_ = roc_auc_score(labels, probs) if len(np.unique(labels)) > 1 else 0.5
    else:
        sens = spec = ppv = npv = auc_ = 0

    lines.append(f"\n--- 核心指标 ---")
    lines.append(f"灵敏度 (Sensitivity/Recall): {sens:.4f}  ({int(sens*100)}% 的病变患者被正确识别)")
    lines.append(f"特异度 (Specificity):       {spec:.4f}  ({int(spec*100)}% 的正常患者被正确排除)")
    lines.append(f"阳性预测值 (PPV/Precision):  {ppv:.4f}")
    lines.append(f"阴性预测值 (NPV):            {npv:.4f}")
    lines.append(f"AUC-ROC:                     {auc_:.4f}")
    lines.append(f"F1-Score:                    {f1_score(labels, preds, zero_division=0):.4f}")

    # 假阴性（漏检）— 临床最关注
    lines.append(f"\n{'='*70}")
    lines.append(f"⚠ 假阴性（漏检）: {len(fn_list)} 例（病变患者被误判为正常）")
    lines.append(f"{'='*70}")
    if fn_list:
        lines.append(f"{'患者ID':<20s} {'真实标签':>8s} {'预测概率':>10s} {'风险等级':>10s}")
        fn_sorted = sorted(fn_list, key=lambda x: x[2], reverse=True)
        for pid, lbl, prob, pred in fn_sorted:
            risk = "高风险" if prob > 0.3 else ("中风险" if prob > 0.1 else "低风险")
            lines.append(f"{str(pid):<20s} {'Abnormal':>8s} {prob:10.4f} {risk:>10s}")
    else:
        lines.append("  ✅ 无假阴性，所有病变患者均被正确检出！")

    # 假阳性
    lines.append(f"\n{'='*70}")
    lines.append(f"假阳性（误报）: {len(fp_list)} 例（正常患者被误判为异常）")
    lines.append(f"{'='*70}")
    if fp_list:
        lines.append(f"{'患者ID':<20s} {'真实标签':>8s} {'预测概率':>10s}")
        fp_sorted = sorted(fp_list, key=lambda x: x[2], reverse=True)
        for pid, lbl, prob, pred in fp_sorted:
            lines.append(f"{str(pid):<20s} {'Normal':>8s} {prob:10.4f}")
    else:
        lines.append("  ✅ 无假阳性！")

    lines.append(f"\n{'='*70}")
    lines.append("报告结束")
    lines.append(f"{'='*70}")

    report = "\n".join(lines)

    if save_path:
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"[INFO] 临床报告已保存: {save_path}")

    return report


# ============================================================================
# 5. 主评估流程
# ============================================================================
def run_evaluation(
    checkpoint_path: str = None,
    device_id: int = 0,
    plot: bool = True,
):
    """
    完整评估流程：
      1. 加载测试集
      2. 加载训练好的模型
      3. 逐患者推理
      4. 计算全量指标
      5. 绘制混淆矩阵 & ROC 曲线
      6. 生成临床报告

    Args:
        checkpoint_path: 模型权重路径
        device_id:       GPU 设备 ID
        plot:            是否绘图
    """
    device = torch.device(f"cuda:{device_id}" if torch.cuda.is_available() else "cpu")
    print(f"[INFO] 评估设备: {device}")

    # ---- 数据 ----
    print("[INFO] 加载测试集...")
    test_samples = collect_image_samples(config.TEST_DIR)

    test_transform = build_val_test_transform(config.IMG_SIZE)
    test_dataset = ColposcopyPatientDataset(
        patient_samples=test_samples,
        transform=test_transform,
        max_images=config.MAX_IMAGES_PER_PATIENT,
    )
    test_loader = DataLoader(
        test_dataset,
        batch_size=config.INFERENCE_BATCH_SIZE,
        shuffle=False,
        collate_fn=image_collate_fn,
        num_workers=0,
        pin_memory=True,
    )

    # ---- 模型 ----
    print("[INFO] 加载模型...")
    model = build_model(device=device)

    if checkpoint_path is None:
        checkpoint_path = os.path.join(config.CHECKPOINT_DIR, "best_model.pth")
    if not os.path.exists(checkpoint_path):
        raise FileNotFoundError(f"Checkpoint 不存在: {checkpoint_path}")

    checkpoint = torch.load(checkpoint_path, map_location=device)
    model.load_state_dict(checkpoint["model_state_dict"])
    print(f"[INFO] 已加载模型: {checkpoint_path}")
    if "val_metrics" in checkpoint:
        print(f"[INFO]   (Checkpoint 时的验证指标: AUC={checkpoint['val_metrics'].get('auc', 'N/A'):.4f})")

    model.eval()

    # ---- 推理 ----
    print("[INFO] 执行测试集推理...")
    all_logits  = []
    all_labels  = []
    all_probs   = []
    all_patient_ids = []

    with torch.no_grad():
        for batch in test_loader:
            images = batch["images"].to(device)
            mask   = batch["mask"].to(device)
            labels = batch["labels"]
            pids   = batch["patient_ids"]

            logits, attn = model(images, mask)
            probs = torch.sigmoid(logits.squeeze(-1))

            all_logits.append(logits.squeeze(-1).cpu())
            all_probs.append(probs.cpu())
            all_labels.append(labels)
            all_patient_ids.extend(pids)

    all_logits = torch.cat(all_logits).numpy()
    all_probs  = torch.cat(all_probs).numpy()
    all_labels = torch.cat(all_labels).numpy()
    all_preds  = (all_probs >= config.CLASSIFICATION_THRESHOLD).astype(int)

    # ---- 计算指标 ----
    metrics = {
        "accuracy":    accuracy_score(all_labels, all_preds),
        "precision":   precision_score(all_labels, all_preds, zero_division=0),
        "recall":      recall_score(all_labels, all_preds, zero_division=0),
        "sensitivity": recall_score(all_labels, all_preds, zero_division=0),
        "f1":          f1_score(all_labels, all_preds, zero_division=0),
    }

    cm_ = confusion_matrix(all_labels, all_preds)
    if cm_.shape == (2, 2):
        tn_, fp_, fn_, tp_ = cm_.ravel()
        metrics["specificity"] = tn_ / (tn_ + fp_) if (tn_ + fp_) > 0 else 0
    else:
        metrics["specificity"] = 0.0

    if len(np.unique(all_labels)) > 1:
        metrics["auc"] = roc_auc_score(all_labels, all_probs)
        metrics["avg_precision"] = average_precision_score(all_labels, all_probs)
    else:
        metrics["auc"] = 0.5
        metrics["avg_precision"] = 0.5

    # ---- 打印 ----
    print_metrics_table(metrics, "测试集最终评估结果")
    print(classification_report(
        all_labels, all_preds,
        target_names=["Normal", "Abnormal"],
        digits=4,
    ))

    # ---- 绘图 ----
    if plot:
        plot_dir = os.path.join(config.RESULT_DIR, f"eval_{config.RUN_TIMESTAMP}")
        os.makedirs(plot_dir, exist_ok=True)

        # 混淆矩阵
        plot_confusion_matrix(
            cm_,
            class_names=["Normal", "Abnormal"],
            save_path=os.path.join(plot_dir, "confusion_matrix.png"),
        )

        # ROC 曲线
        plot_roc_curve(
            all_labels, all_probs,
            save_path=os.path.join(plot_dir, "roc_curve.png"),
        )

    # ---- 临床报告 ----
    report = generate_clinical_report(
        labels=all_labels,
        probs=all_probs,
        patient_ids=all_patient_ids,
        save_path=os.path.join(config.RESULT_DIR,
                               f"clinical_report_{config.RUN_TIMESTAMP}.txt"),
    )
    print(report)

    # ---- 保存数值结果 ----
    results = {
        "metrics": {k: float(v) if isinstance(v, (np.floating, np.integer)) else v
                    for k, v in metrics.items()},
        "confusion_matrix": cm_.tolist(),
    }
    results_path = os.path.join(config.RESULT_DIR, f"eval_results_{config.RUN_TIMESTAMP}.json")
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"[INFO] 评估结果已保存: {results_path}")

    return metrics, all_probs, all_labels


# ============================================================================
# 入口
# ============================================================================
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="阴道镜筛查模型评估")
    parser.add_argument("--checkpoint", type=str, default=None,
                        help="模型权重路径（默认: output/checkpoints/best_model.pth）")
    parser.add_argument("--device", type=int, default=0,
                        help="GPU 设备 ID")
    parser.add_argument("--no-plot", action="store_true",
                        help="禁用绘图")
    args = parser.parse_args()

    run_evaluation(
        checkpoint_path=args.checkpoint,
        device_id=args.device,
        plot=not args.no_plot,
    )
