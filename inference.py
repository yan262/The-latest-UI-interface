"""
==============================================================================
IARCImageBankColpo 阴道镜筛查模型 — 推理预测脚本
==============================================================================
功能：
  1. 单患者推理：输入一个患者的多张阴道镜图像，输出二分类结果
  2. 批量推理：输入患者文件夹列表，批量输出预测结果
  3. 注意力权重可视化：展示哪些帧对决策贡献最大（临床可解释性）
  4. 结果保存：CSV/JSON 格式的诊断报告
==============================================================================
"""

import os
import json
import csv
import numpy as np
from PIL import Image

import torch
import torch.nn.functional as F

import config
from model import build_model
from dataset import build_val_test_transform


# ============================================================================
# 1. 单患者推理核心函数
# ============================================================================
def predict_single_patient(
    model: torch.nn.Module,
    image_paths: list,
    device: torch.device,
    return_attention: bool = True,
) -> dict:
    """
    对一位患者进行推理预测。

    Args:
        model:            训练好的 SwinPatientClassifier 模型
        image_paths:      该患者的所有阴道镜图像路径列表（3~4 张，不限制）
        device:           推理设备
        return_attention: 是否返回注意力权重（用于可解释性分析）

    Returns:
        dict:
            {
                "prediction":      int,    — 0=Normal, 1=Abnormal
                "probability":     float,  — 异常概率 [0, 1]
                "risk_level":      str,    — 风险等级
                "attention_weights": list or None,  — 每张图像的注意力权重
                "image_contributions": list,  — 每张图像的贡献度说明
                "logit":           float,  — 原始 logit
                "num_images":      int,     — 输入图像数
            }
    """
    model.eval()

    # ---- 预处理 ----
    transform = build_val_test_transform(config.IMG_SIZE)

    image_tensors = []
    for p in image_paths:
        try:
            img = Image.open(p).convert("RGB")
            img_tensor = transform(img)
            image_tensors.append(img_tensor)
        except Exception as e:
            print(f"[WARNING] 无法加载图像 {p}: {e}")

    n_images = len(image_tensors)
    if n_images == 0:
        raise ValueError("没有可用图像！")

    # Padding 到 max_images
    while len(image_tensors) < config.MAX_IMAGES_PER_PATIENT:
        image_tensors.append(torch.zeros(3, config.IMG_SIZE, config.IMG_SIZE))

    # Truncate 如果超过
    if len(image_tensors) > config.MAX_IMAGES_PER_PATIENT:
        image_tensors = image_tensors[:config.MAX_IMAGES_PER_PATIENT]
        n_images = config.MAX_IMAGES_PER_PATIENT

    # Stack: [1, M, 3, H, W]
    images = torch.stack(image_tensors, dim=0).unsqueeze(0).to(device)

    # Mask: [1, M]
    mask = torch.zeros(1, config.MAX_IMAGES_PER_PATIENT, dtype=torch.bool, device=device)
    mask[0, :n_images] = True

    # ---- 推理 ----
    with torch.no_grad():
        logits, attn_weights = model(images, mask)
        prob = torch.sigmoid(logits).squeeze().cpu().item()
        logit_val = logits.squeeze().cpu().item()

    pred = 1 if prob >= config.CLASSIFICATION_THRESHOLD else 0

    # ---- 风险等级 ----
    if prob < 0.2:
        risk_level = "低风险 (Low Risk)"
    elif prob < 0.5:
        risk_level = "中低风险 (Low-Moderate Risk)"
    elif prob < 0.7:
        risk_level = "中高风险 (Moderate-High Risk)"
    else:
        risk_level = "高风险 (High Risk)"

    # ---- 注意力权重处理 ----
    attn_list = None
    contributions = None
    if return_attention and attn_weights is not None:
        attn_weights = attn_weights.squeeze(0).cpu().numpy()  # [M]
        attn_list = attn_weights[:n_images].tolist()

        # 生成每张图像的贡献度说明
        contributions = []
        for i in range(n_images):
            w = attn_weights[i]
            if w > 0.5:
                desc = "主导决策帧 (Dominant)"
            elif w > 0.2:
                desc = "重要贡献帧 (Important)"
            elif w > 0.05:
                desc = "辅助参考帧 (Supporting)"
            else:
                desc = "低贡献帧 (Low Contribution)"
            contributions.append({
                "image_path": image_paths[i],
                "weight": float(w),
                "contribution": desc,
            })

    result = {
        "prediction":         pred,
        "prediction_label":   config.LABEL_NAMES[pred],
        "probability":        prob,
        "risk_level":         risk_level,
        "logit":              logit_val,
        "attention_weights":  attn_list,
        "image_contributions": contributions,
        "num_images":         n_images,
    }

    return result


# ============================================================================
# 2. 批量推理（按患者文件夹）
# ============================================================================
def predict_from_patient_folders(
    model: torch.nn.Module,
    patient_folders: list,
    device: torch.device,
    output_csv: str = None,
) -> list:
    """
    批量推理多个患者（每个文件夹对应一位患者，内含多张阴道镜图像）。

    Args:
        model:           训练好的模型
        patient_folders: 患者文件夹路径列表
                         每个文件夹内放置该患者的所有阴道镜图像
        device:          推理设备
        output_csv:      结果保存 CSV 路径（可选）

    Returns:
        results: list of dict，每位患者的预测结果
    """
    results = []

    print(f"\n{'='*70}")
    print(f"批量推理：共 {len(patient_folders)} 位患者")
    print(f"{'='*70}")

    for idx, folder_path in enumerate(patient_folders, 1):
        folder_name = os.path.basename(folder_path)

        # 收集该文件夹下所有图像
        image_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff'}
        image_paths = []
        for fname in sorted(os.listdir(folder_path)):
            ext = os.path.splitext(fname)[1].lower()
            if ext in image_extensions:
                image_paths.append(os.path.join(folder_path, fname))

        if not image_paths:
            print(f"[WARNING] 文件夹 {folder_name} 无图像，跳过")
            continue

        # 推理
        try:
            pred_result = predict_single_patient(
                model, image_paths, device, return_attention=True,
            )
        except Exception as e:
            print(f"[ERROR] 推理 {folder_name} 失败: {e}")
            continue

        pred_result["patient_id"] = folder_name
        pred_result["image_count"] = len(image_paths)
        results.append(pred_result)

        # 打印
        print(f"\n  [{idx}/{len(patient_folders)}] {folder_name}")
        print(f"    图像数: {len(image_paths)}")
        print(f"    预测:   {pred_result['prediction_label']}")
        print(f"    异常概率: {pred_result['probability']:.4f}")
        print(f"    风险等级: {pred_result['risk_level']}")
        if pred_result["image_contributions"]:
            print(f"    图像贡献度:")
            for contrib in pred_result["image_contributions"]:
                fname = os.path.basename(contrib["image_path"])
                print(f"      {fname}: 权重={contrib['weight']:.4f} ({contrib['contribution']})")

    # ---- 保存 CSV ----
    if output_csv and results:
        _save_results_csv(results, output_csv)

    # ---- 汇总统计 ----
    n_normal = sum(1 for r in results if r["prediction"] == 0)
    n_abnormal = sum(1 for r in results if r["prediction"] == 1)
    print(f"\n{'='*70}")
    print(f"批量推理完成: {len(results)} 位患者")
    print(f"  预测 Normal:   {n_normal} ({n_normal/len(results)*100 if results else 0:.1f}%)")
    print(f"  预测 Abnormal: {n_abnormal} ({n_abnormal/len(results)*100 if results else 0:.1f}%)")
    print(f"{'='*70}")

    return results


# ============================================================================
# 3. 单患者文件夹推理（对外接口）
# ============================================================================
def predict_patient_folder(
    model: torch.nn.Module,
    folder_path: str,
    device: torch.device,
) -> dict:
    """
    对外暴露的简单接口：输入一位患者的图像文件夹路径，返回预测结果。
    """
    image_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff'}
    image_paths = []
    for fname in sorted(os.listdir(folder_path)):
        ext = os.path.splitext(fname)[1].lower()
        if ext in image_extensions:
            image_paths.append(os.path.join(folder_path, fname))

    if not image_paths:
        raise FileNotFoundError(f"文件夹 {folder_path} 中未找到图像文件")

    result = predict_single_patient(model, image_paths, device, return_attention=True)
    result["patient_id"] = os.path.basename(folder_path)
    result["image_count"] = len(image_paths)
    return result


# ============================================================================
# 4. 辅助函数
# ============================================================================
def _save_results_csv(results: list, output_path: str):
    """将批量推理结果保存为 CSV 文件。"""
    fieldnames = [
        "patient_id", "prediction", "prediction_label", "probability",
        "risk_level", "image_count", "logit",
    ]
    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(results)
    print(f"[INFO] 结果 CSV 已保存: {output_path}")


def load_model_for_inference(
    checkpoint_path: str = None,
    device_id: int = 0,
):
    """
    加载模型用于推理。

    Args:
        checkpoint_path: checkpoint 文件路径
        device_id:       GPU 设备 ID

    Returns:
        model, device
    """
    device = torch.device(f"cuda:{device_id}" if torch.cuda.is_available() else "cpu")

    if checkpoint_path is None:
        checkpoint_path = os.path.join(config.CHECKPOINT_DIR, "best_model.pth")

    if not os.path.exists(checkpoint_path):
        raise FileNotFoundError(
            f"模型文件不存在: {checkpoint_path}\n"
            f"请先运行 train.py 训练模型，或通过 --checkpoint 指定正确路径。"
        )

    model = build_model(device=device)
    checkpoint = torch.load(checkpoint_path, map_location=device)
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()

    print(f"[INFO] 模型已加载: {checkpoint_path}")
    if "val_metrics" in checkpoint:
        print(f"[INFO] 模型验证 AUC: {checkpoint['val_metrics'].get('auc', 'N/A'):.4f}")

    return model, device


# ============================================================================
# 入口
# ============================================================================
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="阴道镜宫颈病变筛查 — 推理预测",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 单患者推理
  python inference.py --patient "E:/data/Normal/Case 001"

  # 批量推理（推理整个 Normal 文件夹下的所有患者）
  python inference.py --batch "E:/data/Normal"

  # 指定 checkpoint 和阈值
  python inference.py --patient "E:/data/TestPatient" --checkpoint my_model.pth --threshold 0.6
        """,
    )
    parser.add_argument("--patient", type=str, default=None,
                        help="单个患者文件夹路径")
    parser.add_argument("--batch", type=str, default=None,
                        help="批量推理的根目录（内含多个患者子文件夹）")
    parser.add_argument("--checkpoint", type=str, default=None,
                        help="模型权重路径（默认: output/checkpoints/best_model.pth）")
    parser.add_argument("--device", type=int, default=0,
                        help="GPU 设备 ID")
    parser.add_argument("--threshold", type=float, default=config.CLASSIFICATION_THRESHOLD,
                        help=f"二分类阈值（默认: {config.CLASSIFICATION_THRESHOLD}）")
    parser.add_argument("--output", type=str, default=None,
                        help="结果输出 CSV 路径（批量推理时使用）")
    args = parser.parse_args()

    # 更新阈值
    if args.threshold != config.CLASSIFICATION_THRESHOLD:
        config.CLASSIFICATION_THRESHOLD = args.threshold
        print(f"[INFO] 分类阈值已更新为: {args.threshold}")

    # 加载模型
    model, device = load_model_for_inference(args.checkpoint, args.device)

    # 单患者推理
    if args.patient:
        result = predict_patient_folder(model, args.patient, device)
        print(f"\n{'='*50}")
        print(f"  患者:   {result['patient_id']}")
        print(f"  图像数: {result['image_count']}")
        print(f"  预测:   {result['prediction_label']}")
        print(f"  异常概率: {result['probability']:.4f}")
        print(f"  风险等级: {result['risk_level']}")
        print(f"{'='*50}")
        if result.get("image_contributions"):
            print("\n  图像级贡献度（注意力权重）:")
            for contrib in result["image_contributions"]:
                print(f"    {os.path.basename(contrib['image_path'])}: "
                      f"{contrib['weight']:.4f} ({contrib['contribution']})")

        # 保存 JSON
        json_path = os.path.join(config.RESULT_DIR,
                                 f"inference_{result['patient_id']}_{config.RUN_TIMESTAMP}.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False, default=str)
        print(f"\n[INFO] 结果已保存: {json_path}")

    # 批量推理
    elif args.batch:
        batch_root = args.batch
        # 收集该目录下所有子文件夹作为患者文件夹
        patient_folders = []
        for entry in sorted(os.listdir(batch_root)):
            entry_path = os.path.join(batch_root, entry)
            if os.path.isdir(entry_path):
                # 检查是否包含图像文件
                has_images = any(
                    f.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.tiff'))
                    for f in os.listdir(entry_path)
                )
                if has_images:
                    patient_folders.append(entry_path)

        if not patient_folders:
            print(f"[ERROR] 在 {batch_root} 中未找到包含图像的患者文件夹")
        else:
            output_csv = args.output or os.path.join(
                config.RESULT_DIR, f"batch_inference_{config.RUN_TIMESTAMP}.csv"
            )
            results = predict_from_patient_folders(
                model, patient_folders, device, output_csv=output_csv,
            )

    else:
        print("[ERROR] 请指定 --patient 或 --batch")
        parser.print_help()
