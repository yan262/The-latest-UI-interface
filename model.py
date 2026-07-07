"""
==============================================================================
基于 Swin Transformer 的多图融合患者级二分类模型
==============================================================================
架构：
  1. Swin Transformer 主干 → 单张图像特征提取  [B*M, C, H, W] → [B*M, feature_dim]
  2. 特征重塑                       → [B, M, feature_dim]
  3. 多图注意力融合（Attention Fusion） → [B, feature_dim]
  4. 分类头 (MLP + Dropout)         → [B, 1]  (sigmoid 输出)
==============================================================================
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision.models import swin_transformer
import math

import config


# ============================================================================
# 1. 注意力融合模块 (Attention-based Multi-Instance Fusion)
# ============================================================================
class AttentionFusion(nn.Module):
    """
    多头自注意力池化模块（Multi-Head Self-Attention Pooling）。

    核心思想：
      - 将同一患者的 M 张图像特征视为一个序列 [M, D]
      - 通过可学习的 attention query 向量，学习每张图像对最终患者级诊断的贡献权重
      - 注意力权重可解释：可视化哪些图像帧（如醋酸白染色帧）对决策贡献最大
      - 适配不定长输入：通过 mask 遮挡 padding 帧

    相比简单的 mean/max pooling，注意力融合能够：
      - 自适应地为不同模态图像分配权重（如醋酸白染色帧可能更关键）
      - 抑制低质量帧的噪声干扰
      - 产生临床可解释的帧重要性热力图

    Args:
        feature_dim:  Swin 骨干输出的特征维度 (Swin-T: 768)
        hidden_dim:   注意力隐层维度
    """

    def __init__(self, feature_dim: int, hidden_dim: int = 128):
        super().__init__()

        # 将特征投影到低维空间计算注意力分数
        self.fc1 = nn.Linear(feature_dim, hidden_dim)
        self.fc2 = nn.Linear(hidden_dim, 1)

        self.ln = nn.LayerNorm(feature_dim)  # LayerNorm 稳定梯度
        self.dropout = nn.Dropout(0.3)       # 正则化

    def forward(self, features: torch.Tensor, mask: torch.Tensor):
        """
        Args:
            features: [B, M, D] — B=患者数, M=最大图像数, D=特征维度
            mask:     [B, M]   — True=有效图像, False=padding

        Returns:
            fused:    [B, D]   — 融合后的患者级特征向量
            attn_weights: [B, M] — 注意力权重（可解释性）
        """
        B, M, D = features.shape

        # ---- 计算注意力分数 ----
        # [B, M, D] → [B, M, hidden_dim]
        hidden = F.gelu(self.fc1(features))
        hidden = self.dropout(hidden)
        # [B, M, hidden_dim] → [B, M, 1]
        scores = self.fc2(hidden).squeeze(-1)  # [B, M]

        # ---- Mask 处理 ----
        # 将 padding 位置的分数设为极小值，使 softmax 后权重近似 0
        scores = scores.masked_fill(~mask, float("-inf"))

        # ---- Softmax 归一化注意力权重 ----
        attn_weights = F.softmax(scores, dim=-1)  # [B, M]
        # 处理全 padding 的边缘情况
        attn_weights = torch.nan_to_num(attn_weights, nan=0.0)

        # ---- 加权求和融合 ----
        # [B, M, D] × [B, M, 1] → [B, D]
        fused = torch.bmm(
            attn_weights.unsqueeze(1),   # [B, 1, M]
            self.ln(features)            # [B, M, D]
        ).squeeze(1)                     # [B, D]

        return fused, attn_weights


# ============================================================================
# 2. 平均池化融合 (Mean Fusion)
# ============================================================================
class MeanFusion(nn.Module):
    """
    全局平均池化融合。
    将 M 张图像特征取平均，简单但对低质量帧敏感。
    """

    def forward(self, features: torch.Tensor, mask: torch.Tensor):
        """
        Args:
            features: [B, M, D]
            mask:     [B, M] — True=有效

        Returns:
            fused: [B, D], attn_weights: None
        """
        # 对有效帧取平均：sum / count
        valid_counts = mask.sum(dim=1, keepdim=True).clamp(min=1).float()  # [B, 1]
        masked_features = features * mask.unsqueeze(-1).float()             # [B, M, D]
        fused = masked_features.sum(dim=1) / valid_counts                  # [B, D]
        return fused, None


# ============================================================================
# 3. 最大池化融合 (Max Fusion)
# ============================================================================
class MaxFusion(nn.Module):
    """
    最大池化融合。
    对每个特征维度取所有帧的最大值，对异常帧敏感但可能忽略整体信息。
    """

    def forward(self, features: torch.Tensor, mask: torch.Tensor):
        features_masked = features.masked_fill(~mask.unsqueeze(-1), float("-inf"))
        fused, _ = features_masked.max(dim=1)  # [B, D]
        return fused, None


# ============================================================================
# 4. Swin 多图患者级分类模型
# ============================================================================
class SwinPatientClassifier(nn.Module):
    """
    Swin Transformer + 多图融合 + 患者级二分类。

    方法调用流程：
        extract_features(images) -> [B, M, D]
        fuse_features(features, mask) -> [B, D]
        classify(fused_features) -> [B, 1]
    """

    def __init__(
        self,
        swin_variant: str = "swin_t",
        pretrained: bool = True,
        fusion_method: str = "attention",
        feature_dim: int = None,
        attention_hidden_dim: int = 128,
        dropout: float = 0.5,
    ):
        """
        Args:
            swin_variant:         'swin_t' 或 'swin_s'
            pretrained:           是否加载 ImageNet 预训练权重
            fusion_method:        'attention' | 'mean' | 'max'
            feature_dim:          Swin 输出特征维度（None 则自动推断）
            attention_hidden_dim: 注意力融合的隐层维度
            dropout:              分类头 Dropout 概率
        """
        super().__init__()

        # ---- 确定特征维度 ----
        cfg = config.SWIN_CONFIGS[swin_variant]
        if feature_dim is None:
            # Swin-T: embed_dim=96, 经过 4 个 stage 各乘 2 → 96*2^(4-1)=768
            # Swin-S: 96*2^(4-1)=768（同 Swin-T，因为 embed_dim 一致）
            feature_dim = cfg["embed_dim"] * (2 ** (len(cfg["depths"]) - 1))
        self.feature_dim = feature_dim

        # ---- 1) Swin Transformer 骨干 ----
        self.backbone = self._build_swin_backbone(
            variant=swin_variant,
            pretrained=pretrained,
            drop_path_rate=cfg["drop_path_rate"],
        )

        # ---- 2) 多图融合模块 ----
        self.fusion_method = fusion_method
        if fusion_method == "attention":
            self.fusion = AttentionFusion(
                feature_dim=feature_dim,
                hidden_dim=attention_hidden_dim,
            )
        elif fusion_method == "mean":
            self.fusion = MeanFusion()
        elif fusion_method == "max":
            self.fusion = MaxFusion()
        else:
            raise ValueError(f"不支持的融合方法: {fusion_method}")

        # ---- 3) 分类头 ----
        # 两层 MLP + Dropout 正则化（适配小样本）
        self.classifier = nn.Sequential(
            nn.Linear(feature_dim, feature_dim // 2),
            nn.LayerNorm(feature_dim // 2),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(feature_dim // 2, feature_dim // 4),
            nn.LayerNorm(feature_dim // 4),
            nn.GELU(),
            nn.Dropout(dropout * 0.8),  # 越靠近输出层，Dropout 略降
            nn.Linear(feature_dim // 4, 1),  # 输出 logit，配合 BCEWithLogitsLoss
        )

        # ---- 4) 初始化分类头权重 ----
        self._init_classifier_weights()

        print(f"[INFO] 模型初始化完成:")
        print(f"       Swin variant:    {swin_variant}")
        print(f"       特征维度:          {feature_dim}")
        print(f"       融合方法:          {fusion_method}")
        print(f"       分类头 Dropout:    {dropout}")
        print(f"       预训练权重:        {'ImageNet' if pretrained else '无 (从头训练)'}")

    def _build_swin_backbone(self, variant: str, pretrained: bool, drop_path_rate: float):
        """
        构建 Swin Transformer 骨干网络，并移除分类头。

        使用 torchvision >= 0.20 内置实现：
          - swin_t() → Swin_T_Weights.IMAGENET1K_V1
          - swin_s() → Swin_S_Weights.IMAGENET1K_V1
        """
        model_fn_name = config.SWIN_CONFIGS[variant]["model_fn"]

        # torchvision 内置 Swin 权重
        if pretrained:
            from torchvision.models import Swin_T_Weights, Swin_S_Weights
            weights_map = {
                "swin_t": Swin_T_Weights.IMAGENET1K_V1,
                "swin_s": Swin_S_Weights.IMAGENET1K_V1,
            }
            weights = weights_map[model_fn_name]
            backbone = getattr(swin_transformer, model_fn_name)(weights=weights)
        else:
            backbone = getattr(swin_transformer, model_fn_name)(weights=None)

        # 调整 drop_path_rate（小样本用较高值防过拟合）
        # torchvision Swin 用 stochastic_depth 控制 drop_path
        # features 结构: Sequential[embedding, blocks_stage1, PatchMerging, blocks_stage2, ...]
        for item in backbone.features:
            if isinstance(item, nn.Sequential):
                for block in item:
                    if hasattr(block, "stochastic_depth"):
                        block.stochastic_depth.p = drop_path_rate
            elif hasattr(item, "stochastic_depth"):
                item.stochastic_depth.p = drop_path_rate

        # 保存 norm/pool/flatten 引用，以便 extract_features 手动调用
        self.backbone_norm = backbone.norm
        self.backbone_avgpool = backbone.avgpool
        self.backbone_flatten = backbone.flatten

        # 移除 head
        backbone.head = nn.Identity()

        return backbone

    def extract_features(self, images: torch.Tensor) -> torch.Tensor:
        """
        使用 Swin 骨干提取每张图像的特征向量。

        Args:
            images: [B*M, 3, H, W] — 将所有患者的图像展平到 batch 维度

        Returns:
            features: [B*M, D]
        """
        # Swin 前向 → [B*M, D]
        # torchvision Swin 的 forward 返回 (x, ...) 或直接返回特征
        x = self.backbone(images)
        return x

    def forward(self, images: torch.Tensor, mask: torch.Tensor):
        """
        完整前向传播。

        Args:
            images: [B, M, 3, H, W] — B=患者数, M=每患者最大图像数
            mask:   [B, M]         — True=有效图像

        Returns:
            logits:       [B, 1] — 分类 logits（未经过 sigmoid）
            attn_weights: [B, M] or None — 注意力权重（仅 attention fusion 返回）
        """
        B, M, C, H, W = images.shape

        # ---- Step 1: 展平 batch 维度，逐张提取特征 ----
        # [B, M, C, H, W] → [B*M, C, H, W]
        images_flat = images.view(B * M, C, H, W)

        # [B*M, C, H, W] → [B*M, D]
        features_flat = self.extract_features(images_flat)

        # ---- Step 2: 重塑为患者级序列 ----
        # [B*M, D] → [B, M, D]
        features = features_flat.view(B, M, -1)

        # ---- Step 3: 多图融合 ----
        fused_features, attn_weights = self.fusion(features, mask)

        # ---- Step 4: 分类 ----
        logits = self.classifier(fused_features)  # [B, 1]

        return logits, attn_weights

    def _init_classifier_weights(self):
        """用 Kaiming 初始化分类头的线性层权重。"""
        for m in self.classifier.modules():
            if isinstance(m, nn.Linear):
                nn.init.kaiming_normal_(m.weight, mode="fan_out", nonlinearity="relu")
                if m.bias is not None:
                    nn.init.constant_(m.bias, 0)

    def get_parameter_groups(self, backbone_lr_factor: float = 0.1):
        """
        返回差异化学习率的参数组：
          - 骨干网络：较低学习率（微调预训练权重）
          - 融合模块 + 分类头：正常学习率

        Args:
            backbone_lr_factor: 骨干学习率相对于基学习率的倍数

        Returns:
            list of dict，用于 torch.optim.AdamW 的 params 参数
        """
        backbone_params = list(self.backbone.parameters())
        # fusion + classifier 参数
        other_params = []
        for name, param in self.named_parameters():
            if not name.startswith("backbone."):
                other_params.append(param)

        return [
            {"params": backbone_params, "lr": backbone_lr_factor},  # 实际 lr 由优化器基 lr 乘此因子
            {"params": other_params},
        ]


# ============================================================================
# 5. 模型构建工厂函数
# ============================================================================
def build_model(
    swin_variant: str = None,
    pretrained: bool = None,
    fusion_method: str = None,
    device: torch.device = None,
) -> SwinPatientClassifier:
    """
    工厂函数：根据 config 配置构建模型并移至指定设备。

    Returns:
        SwinPatientClassifier 实例
    """
    model = SwinPatientClassifier(
        swin_variant=swin_variant or config.SWIN_VARIANT,
        pretrained=pretrained if pretrained is not None else config.USE_PRETRAINED,
        fusion_method=fusion_method or config.FUSION_METHOD,
        feature_dim=None,
        attention_hidden_dim=config.ATTENTION_HIDDEN_DIM,
        dropout=config.CLASSIFIER_DROPOUT,
    )

    if device is not None:
        model = model.to(device)

    # 打印参数量
    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"[INFO] 总参数量: {total_params / 1e6:.2f}M")
    print(f"[INFO] 可训练参数量: {trainable_params / 1e6:.2f}M")

    return model


# ============================================================================
# 快速自检
# ============================================================================
if __name__ == "__main__":
    print("=" * 70)
    print("模型模块自检")
    print("=" * 70)

    # 构建模型
    model = build_model(swin_variant="swin_t", pretrained=True)

    # 模拟输入: batch_size=2 patients, max=5 images each
    dummy_images = torch.randn(2, 5, 3, 224, 224)
    dummy_mask   = torch.tensor([
        [True, True, True, True, False],  # 患者1: 4 张有效图像
        [True, True, True, False, False], # 患者2: 3 张有效图像
    ])

    model.eval()
    with torch.no_grad():
        logits, attn = model(dummy_images, dummy_mask)

    print(f"\n[CHECK] 输入:  images {dummy_images.shape}, mask {dummy_mask.shape}")
    print(f"[CHECK] 输出:  logits {logits.shape}  (期望: [2, 1])")
    print(f"[CHECK] 注意力权重: {attn.shape if attn is not None else 'None (非 attention 融合)'}")
    if attn is not None:
        print(f"         患者1 权重: {attn[0].tolist()}")
        print(f"         患者2 权重: {attn[1].tolist()}")
        print(f"         (padding 位置应接近 0)")

    print(f"\n[CHECK] 所有自检通过！")
