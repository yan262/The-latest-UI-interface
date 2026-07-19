# 宫颈癌阴道镜AI筛查可视化Web系统

基于 **Swin-Transformer 多图融合** 的患者级二分类模型前端展示平台。

---

## 🧠 模型信息

| 项目 | 详情 |
|------|------|
| 架构 | Swin-T + Attention Multi-Instance Fusion |
| 参数量 | 27.99M |
| 输入 | 单患者 3~4 张阴道镜图像 (224×224) |
| 输出 | Normal / Abnormal 二分类 + 概率 + 注意力权重 |

### 当前部署模型性能

| 指标 | 值 |
|------|-----|
| 验证集 AUC | **0.9064** |
| 验证集 Acc | 0.7436 |
| 验证集 F1 | 0.6154 |
| 推理设备 | CUDA (NVIDIA RTX 3050 Ti) |
| 单次推理耗时 | ~0.5s (4 张图) |

### 5 折交叉验证结果

| Fold | Val AUC | Test AUC | Test F1 |
|------|---------|----------|---------|
| 1 | 0.8045 | 0.8000 | 0.4286 |
| 2 | 0.9621 | 0.8963 | 0.7143 |
| 3 | 0.7445 | **0.9231** | 0.8333 |
| 4 | 0.8205 | 0.9028 | 0.8000 |
| 5 | 0.9298 | 0.7969 | 0.6923 |
| **Avg** | **0.8523** | **0.8638 ± 0.052** | **0.6937** |

---

## 📋 项目结构

```
web_app/
├── index.html           # 前端完整单文件（Vue3 + Element Plus + Tailwind + ECharts）
├── backend_server.py    # FastAPI 推理服务（已接入真实 Swin-Transformer 模型）
├── requirements.txt     # Python 依赖
└── README.md            # 本文件
```

---

## 🚀 快速启动（两个终端）

前端页面和推理模型后端需要分别运行：一个终端负责 FastAPI + PyTorch 模型，一个终端负责 Vue3 前端页面。

### 终端 1：启动推理模型后端

```powershell
cd E:\My_dataset\cervical_screening_project\web_app
conda activate 你的pytorch环境名
pip install -r requirements.txt
python backend_server.py
```

> 注意：ML 依赖 (torch, torchvision, pillow, numpy, sklearn) 需已在 conda 环境中安装。

服务启动时会自动从 `E:\My_dataset\cervical_screening_project\output\checkpoints` 加载最新可用的 `.pth` 权重。

服务启动在 `http://localhost:8000`：
- API 文档（Swagger）：`http://localhost:8000/docs`
- 健康检查：`http://localhost:8000/api/health`
- 模型信息：`http://localhost:8000/api/model_info`

### 后端数据库与登录账号

后端启动时会自动创建 SQLite 数据库：

```powershell
E:\My_dataset\cervical_screening_project\runtime\colposcreen.db
```

首次启动会初始化两个账号：

| 角色 | 用户名 | 初始密码 |
|------|--------|----------|
| 系统管理员 | admin | 123456 |
| 医护用户 | doctor | 123456 |

认证接口：

- `POST /api/auth/login`
- `GET /api/auth/me`

生产部署前建议设置环境变量：

```powershell
$env:COLPOSCREEN_SECRET_KEY="请替换为随机长密钥"
$env:COLPOSCREEN_DATABASE_PATH="E:\My_dataset\cervical_screening_project\runtime\colposcreen.db"
```

### 终端 2：启动 Vue3 前端页面

```powershell
cd E:\My_dataset\cervical_screening_project\web_app\vue_frontend
npm install
npm run dev
```

前端默认运行在 `http://127.0.0.1:5173/`。如果端口被占用，Vite 可能自动切到 `5174`，请以终端输出的地址为准。

简单记法：
- `8000` = FastAPI 推理模型后端
- `5173/5174` = Vue3 前端页面

---

## 📡 API 接口规范

### POST `/api/predict`

**请求**：`multipart/form-data`，字段名 `files`（可重复）

```bash
curl -X POST http://localhost:8000/api/predict \
  -F "files=@image1.jpg" \
  -F "files=@image2.jpg" \
  -F "files=@image3.jpg"
```

**成功响应** (200)：

```json
{
  "prediction":         1,
  "prediction_label":   "Abnormal",
  "normal_prob":        0.23,
  "abnormal_prob":      0.77,
  "inference_time":     1.3521,
  "num_images":         3,
  "risk_level":         "高风险 (High Risk)",
  "attention_weights":  [0.35, 0.28, 0.22]
}
```

**错误响应** (400/500)：

```json
{
  "detail": "文件格式不支持（仅允许 JPG/JPEG/PNG）"
}
```

---

## 🎨 前端功能清单

| 功能模块 | 特性 | 状态 |
|----------|------|------|
| **图片上传** | 点击选择 + 拖拽上传 | ✅ |
| | 批量多选 | ✅ |
| | 格式/大小校验 | ✅ |
| | 缩略图预览 | ✅ |
| | 一键清空 | ✅ |
| **推理控制** | 未上传图片时按钮置灰 | ✅ |
| | 加载动画 + 防重复点击 | ✅ |
| | 网络/后端异常弹窗 | ✅ |
| **结果展示** | 大字诊断结论 | ✅ |
| | ECharts 双柱状图（概率） | ✅ |
| | 推理耗时/图像数量卡片 | ✅ |
| | 正常蓝色框 / 异常红色框 | ✅ |
| | 注意力权重可视化 | ✅ |
| **附加功能** | 图片全屏预览 | ✅ |
| | 项目说明帮助弹窗 | ✅ |
| | 深色/浅色模式切换 | ✅ |
| | 诊断报告导出 TXT | ✅ |
| | 历史记录面板（localStorage 持久化）| ✅ |
| **UI/UX** | 医疗专业简约风（浅蓝+白色+淡粉）| ✅ |
| | 响应式布局（电脑大屏/笔记本）| ✅ |
| | 深色模式适配 | ✅ |

---

## 🏗️ 技术栈

| 层级 | 技术 |
|------|------|
| 前端框架 | Vue 3 (CDN, Composition API) |
| UI 组件库 | Element Plus |
| CSS 框架 | Tailwind CSS v3 |
| 图表 | Apache ECharts 5 |
| HTTP 客户端 | Axios |
| 后端框架 | FastAPI (Python) |
| 模型 | Swin-Transformer (Swin-T) + 注意力多图融合 |

---

## ⚠️ 免责声明

本系统仅供 **科研演示与教学参考**，**不可替代专业医师诊断**。任何临床决策请以病理活检金标准为准。
## Deployment and Credentials

Build the Vue application before serving it from FastAPI. The backend mounts only
`vue_frontend/dist`; it never exposes backend source files or runtime data.

```powershell
cd web_app\vue_frontend
npm.cmd run build

cd ..
uvicorn backend_server:app --host 0.0.0.0 --port 8000
```

The default SQLite path is `runtime/colposcreen.db`, outside the static frontend
directory. Set these environment variables before a production startup:

```powershell
$env:COLPOSCREEN_SECRET_KEY="replace-with-a-long-random-secret"
$env:COLPOSCREEN_DATABASE_PATH="E:\colposcreen-runtime\colposcreen.db"
$env:COLPOSCREEN_ADMIN_PASSWORD="replace-the-admin-seed-password"
$env:COLPOSCREEN_DOCTOR_PASSWORD="replace-the-doctor-seed-password"
```

`admin / 123456` and `doctor / 123456` are development-only defaults and emit a
startup warning. Seed-password variables apply when the database first creates
the accounts. To rotate existing seed accounts, set the new passwords and run
one controlled startup with `COLPOSCREEN_ROTATE_SEED_PASSWORDS=true`; remove the
rotation flag immediately afterward.

Model loading occurs during FastAPI lifespan startup, including when launched
with `uvicorn backend_server:app`. Set `COLPOSCREEN_LOAD_MODEL_ON_STARTUP=false`
only for lightweight non-inference processes such as authentication tests.

Authentication endpoints include `POST /api/auth/login`, `GET /api/auth/me`, and
`POST /api/auth/logout`. Logout requires a bearer token, records an audit event,
and returns `{ "ok": true }`. Tokens are stateless and remain cryptographically
valid until their expiry; clients must discard the token after logout.
