# Kaggle Colposcopy Images — 阴道镜宫颈病变筛查

基于 **Swin Transformer** 的图像级二分类模型，用于阴道镜单张图像宫颈病变辅助筛查。

---

## 项目概览

| 项目 | 说明 |
|------|------|
| 任务 | 图像级二分类（Normal 正常 / Abnormal 异常） |
| 数据集 | [Kaggle Colposcopy Images](https://www.kaggle.com/datasets/), 已预划分 Train / Validation / Test |
| 主干网络 | Swin Transformer (Swin-T)，ImageNet 预训练 |
| 融合策略 | 注意力融合（兼容多图；当前 M=1 单图） |
| 评估指标 | Accuracy / Precision / Recall / F1 / AUC-ROC / Sensitivity / Specificity |
| 框架 | PyTorch 2.5 + torchvision 0.20 |
| Web 部署 | FastAPI 推理服务 + Vue3 前端（`web_app/`） |

---

## 目录结构

```
cervical_screening_project/
│
├── config.py              # 全局配置（路径、超参、增强策略、模型参数）
├── dataset.py             # 图像级数据集加载、预划分读取、数据增强、DataLoader
├── model.py               # Swin-T 骨干 + 注意力融合 + 分类头
├── train.py               # 训练循环、验证、早停、K 折交叉验证
├── evaluate.py            # 评估指标、ROC 曲线、混淆矩阵、临床报告
├── inference.py           # 单图 / 批量推理预测
├── __init__.py            # 包标识
├── README.md              # 本文件
│
├── web_app/               # Web 可视化推理系统
│   ├── index.html         # 前端单文件（Vue3 + Element Plus + ECharts）
│   ├── backend_server.py  # FastAPI 推理服务
│   ├── requirements.txt   # Web 依赖
│   └── README.md          # Web 子系统文档
│
└── output/                # 自动生成
    ├── checkpoints/       # 模型权重（best_model.pth）
    ├── logs/              # TensorBoard 日志
    └── results/           # 评估结果 JSON / CSV / PNG / TXT
```

---

## 环境要求

```bash
pip install torch>=2.0 torchvision>=0.15 pillow numpy scikit-learn matplotlib tensorboard
```

核心依赖：

| 包 | 最低版本 | 用途 |
|---|---------|------|
| PyTorch | 2.0 | 深度学习框架 |
| torchvision | 0.15 | Swin Transformer 内置实现 |
| scikit-learn | 1.0 | 评估指标、混淆矩阵 |
| matplotlib | 3.5 | ROC 曲线、混淆矩阵可视化 |
| tensorboard | 2.10 | 训练日志可视化 |

Web 子系统额外依赖：

```bash
cd web_app
pip install -r requirements.txt   # fastapi, uvicorn, python-multipart
```

---

## 数据集

### 来源

Kaggle Colposcopy Images — 阴道镜图像数据集，**已预划分为 Train / Test / Validation** 三个子集，每个子集内含 `Normal` 和 `Abnormal` 两个类别文件夹。

### 目录结构

```
Splitdata/
├── Train/
│   ├── Normal/        # 训练集正常图像
│   └── Abnormal/      # 训练集异常图像
├── Validation/
│   ├── Normal/        # 验证集正常图像
│   └── Abnormal/      # 验证集异常图像
└── Test/
    ├── Normal/        # 测试集正常图像
    └── Abnormal/      # 测试集异常图像
```

### 数据集路径

默认路径已配置在 `config.py`：

```python
DATA_ROOT = r"E:\My_dataset\DataSet\Kaggle Colposcopy Images\Dataset Colposcopy images\Splitdata"
```

---

## 快速开始

### 1. 确认数据集路径

确认 `config.py` 中 `DATA_ROOT` 指向正确的数据集根目录。数据集应包含 `Train`、`Validation`、`Test` 三个子文件夹。

### 2. 训练模型

```bash
# 标准训练（使用预划分 + WeightedRandomSampler + 早停）
python train.py --mode train --device 0

# 5 折图像级交叉验证（小样本金标准评估）
python train.py --mode kfold --k 5 --device 0

# 从断点恢复训练
python train.py --mode train --resume output/checkpoints/best_model_xxx.pth
```

训练过程中监控：

```bash
tensorboard --logdir output/logs
```

### 3. 评估模型

```bash
# 在测试集上完整评估（含混淆矩阵图、ROC 曲线、临床报告）
python evaluate.py --checkpoint output/checkpoints/best_model.pth --device 0
```

输出文件：
- `output/results/confusion_matrix.png` — 混淆矩阵图
- `output/results/roc_curve.png` — ROC 曲线
- `output/results/clinical_report_*.txt` — 结构化临床报告
- `output/results/eval_results_*.json` — 数值结果

### 4. 推理预测

```bash
# 单张图像推理
python inference.py --image "path/to/image.jpg"

# 单患者推理（多图融合，输入图像文件夹）
python inference.py --patient "path/to/patient_folder"

# 批量推理（整个类别文件夹）
python inference.py --batch "path/to/Abnormal"

# 指定自定义阈值（默认 0.5）
python inference.py --image "path/to/image.jpg" --threshold 0.7
```

### 5. 启动 Web 前后端（两个终端）

前端页面和推理模型后端需要分别占用一个终端窗口。建议先启动后端，再启动前端。

**终端 1：启动 FastAPI 推理模型后端**

```powershell
cd E:\My_dataset\cervical_screening_project\web_app
conda activate 你的pytorch环境名
pip install -r requirements.txt
python backend_server.py
```

后端默认监听 `http://127.0.0.1:8000`，启动时会自动从 `output/checkpoints/` 加载最新可用的 `.pth` 权重。

可用检查地址：
- API 文档：`http://127.0.0.1:8000/docs`
- 健康检查：`http://127.0.0.1:8000/api/health`
- 模型信息：`http://127.0.0.1:8000/api/model_info`

**终端 2：启动 Vue3 前端页面**

```powershell
cd E:\My_dataset\cervical_screening_project\.worktrees\frontend-logic-optimization\web_app\vue_frontend
npm install
npm run dev
```

前端默认运行在 `http://127.0.0.1:5173/`。如果端口被占用，Vite 可能自动切到 `5174`，以终端输出的地址为准。

简单记法：
- `8000` = FastAPI 推理模型后端
- `5173/5174` = Vue3 前端页面

---

## 标签映射

| 类别 | 标签 | 说明 |
|------|------|------|
| Normal | 0 | 正常，无需转诊 |
| Abnormal | 1 | 异常（含 LSIL/HSIL/癌症等宫颈病变），需转诊 |

---

## 关键设计说明

### 数据增强策略（阴道镜专用）

| 操作 | 强度 | 原因 |
|------|------|------|
| 旋转 | ±15° | 探头角度微调 |
| 色彩亮度/对比度 | ±0.15 | 光源变化 |
| 色彩饱和度 | ±0.10 | **保守** — 醋酸白染色饱和度有诊断意义 |
| 色相 | ±0.02 | **极保守** — 色调变化会改变染色特征 |
| 随机水平翻转 | p=0.5 | 左右镜像不影响诊断 |
| 随机垂直翻转 | p=0.3 | 不同体位下的上下翻转 |
| 高斯模糊 | ❌ 不使用 | 可能模糊病灶边界 |
| RandomErasing | ❌ 不使用 | 可能抹除小病灶区域 |

### 类别不平衡处理

训练集使用 `WeightedRandomSampler` 进行重采样，使每个 batch 中 Normal 和 Abnormal 样本均衡出现。配合 `BCEWithLogitsLoss` 的 `pos_weight` 参数（默认 1.23，即 Abnormal 类损失权重 ≈ 1.23×），双重缓解类别不平衡问题。

### 多图注意力融合 vs 平均池化

模型架构本身支持三种融合策略，通过 `config.py` 中的 `FUSION_METHOD` 切换：

| 方法 | 优点 | 缺点 |
|------|------|------|
| **注意力融合（默认）** | 自动学习帧重要性、产生可解释权重、抗噪声帧干扰 | 参数略多 |
| 平均池化 | 简单、无额外参数 | 低质量帧稀释整体特征 |
| 最大池化 | 保留显著特征 | 丢失整体信息 |

当前数据集为单张图像（`MAX_IMAGES_PER_PATIENT = 1`），融合模块退化为恒等映射；切换回患者级多图数据时模型无需修改。

### 差异化学习率

```
骨干网络 (Swin-T):  1e-4 × 0.1 = 1e-5  （微调预训练权重）
融合模块 + 分类头:   1e-4               （从头训练）
```

### 混合精度训练 (AMP)

使用 `torch.amp` 自动混合精度训练，减少显存占用约 30%~50%，同时加速训练，对模型精度无明显影响。

### 学习率调度

`CosineAnnealingLR` + 5 epoch 线性 Warmup，使训练初期稳定、后期平滑收敛。

---

## 配置速查（`config.py` 关键参数）

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `IMG_SIZE` | 224 | 输入图像尺寸 |
| `MAX_IMAGES_PER_PATIENT` | 1 | 每样本图像数（图像级训练=1） |
| `SWIN_VARIANT` | `"swin_t"` | 骨干网络（`swin_t` / `swin_s`） |
| `FUSION_METHOD` | `"attention"` | 融合方法（`attention` / `mean` / `max`） |
| `CLASSIFIER_DROPOUT` | 0.5 | 分类头 Dropout 率 |
| `BATCH_SIZE` | 16 | 每批次图像数 |
| `NUM_EPOCHS` | 80 | 最大训练轮次 |
| `LEARNING_RATE` | 1e-4 | 基学习率 |
| `BACKBONE_LR_FACTOR` | 0.1 | 骨干学习率衰减因子 |
| `WARMUP_EPOCHS` | 5 | 学习率预热轮次 |
| `EARLY_STOPPING_PATIENCE` | 15 | 早停耐心值 |
| `WEIGHT_DECAY` | 1e-4 | 权重衰减系数 |
| `POS_WEIGHT` | 1.23 | Abnormal 类损失权重（Normal≈1006 / Abnormal≈816） |
| `K_FOLDS` | 5 | K 折交叉验证折数 |
| `CLASSIFICATION_THRESHOLD` | 0.5 | 二分类阈值 |
| `USE_AMP` | True | 是否启用混合精度训练 |
| `GRAD_CLIP_NORM` | 1.0 | 梯度裁剪最大范数 |
| `LR_SCHEDULER` | `"cosine"` | 学习率调度策略 |

---

## 模型架构图

```
输入: 单张阴道镜图像 (M=1 时)
      [B, M=1, 3, 224, 224]
          │
          ▼
┌─────────────────────────────────┐
│  Swin-T Backbone（权重共享）      │
│  - Patch Embedding              │
│  - 4× Swin Transformer Stage   │
│  - Global Avg Pool              │
│  output: [B*M, 768]            │
└─────────────────────────────────┘
          │ reshape
          ▼
    [B, M, 768]
          │
          ▼
┌─────────────────────────────────┐
│  Attention Fusion               │
│  - Linear(768 → 128) + GELU    │
│  - Linear(128 → 1) → scores    │
│  - Mask padding → softmax      │
│  - Weighted sum → [B, 768]     │
│  - 返回 attention_weights      │
└─────────────────────────────────┘
          │ [B, 768]
          ▼
┌─────────────────────────────────┐
│  Classifier Head                │
│  Linear(768 → 384) + LN + GELU │
│  Dropout(0.5)                  │
│  Linear(384 → 192) + LN + GELU │
│  Dropout(0.4)                  │
│  Linear(192 → 1) → logit       │
└─────────────────────────────────┘
          │ [B, 1]
          ▼
    sigmoid → 异常概率 [0, 1]
```

---

## 输出示例

### 训练日志

```
Epoch  10 | Batch   5/35 | Loss: 0.3241 | LR: 9.87e-05
=== Epoch  10 总结 (耗时 12.3s) ===
Train Loss: 0.2891
Val   Loss: 0.3124 | Acc: 0.8462 | Prec: 0.8235 | Rec: 0.8750 | F1: 0.8485
Val   AUC:  0.8912 | Sens: 0.8750 | Spec: 0.8235
[EarlyStopping] AUC 提升至 0.8912
```

### 推理输出

```
图像:   AAA1_002.jpg
预测:   Abnormal
异常概率: 0.8723
风险等级: 高风险 (High Risk)
```

### Web 推理服务

```
POST /api/predict  →  {
  "prediction": 1,
  "prediction_label": "Abnormal",
  "normal_prob": 0.23,
  "abnormal_prob": 0.77,
  "inference_time": 0.52,
  "risk_level": "高风险 (High Risk)"
}
```

---

## 额外优化方向

1. **分层解冻训练**：前 10 轮冻结 Swin 骨干，只训练融合+分类头
2. **测试时增强 (TTA)**：推理时多尺度+翻转，平均概率
3. **自监督预训练**：在阴道镜图像上做 MoCo v3 / DINO
4. **模态感知融合**：为不同采集模态（生理盐水/醋酸白/绿光/碘染色）添加类型编码
5. **HPV 状态辅助**：将 HPV 阳性/阴性作为额外特征与图像特征拼接
6. **Swin V2**：替换为 `swin_v2_t` 获得更好的训练稳定性
7. **患者级扩展**：将 `MAX_IMAGES_PER_PATIENT` 设为 >1 恢复多图融合模式

---

## License

本项目仅供学术研究与临床辅助决策参考，不可替代专业医师诊断。
