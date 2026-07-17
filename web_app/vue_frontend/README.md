# 宫颈癌阴道镜AI筛查 Vue 前端

这是配套 FastAPI 后端的 Vue3 + Element Plus + Tailwind CSS + ECharts 前端工程。

## 页面设计

- 顶部导航区：项目名称、模型状态、深色/浅色模式、帮助弹窗。
- 图片上传输入区：点击选择、多图拖拽、格式和大小校验、缩略图预览、原图放大、清空。
- 推理控制区：未上传时禁用，推理中 loading，失败弹窗。
- 预测结果可视化区：诊断结论、Normal/Abnormal 概率柱状图、耗时和图片数量卡片、TXT 导出。
- 历史记录区：自动保存最近 12 次诊断，包含缩略图、结果、概率和时间。

## 后端接口标准示例

请求：

```http
POST /api/predict
Content-Type: multipart/form-data

files: image1.jpg
files: image2.jpg
files: image3.jpg
```

返回：

```json
{
  "prediction": 1,
  "prediction_label": "Abnormal",
  "normal_prob": 0.23,
  "abnormal_prob": 0.77,
  "inference_time": 1.35,
  "num_images": 4,
  "risk_level": "High Risk",
  "attention_weights": [0.35, 0.28, 0.22, 0.15]
}
```

## 安装前端依赖

```bash
cd web_app/vue_frontend
npm install
```

## 使用 mock 后端联调

```bash
cd web_app
pip install fastapi uvicorn python-multipart pydantic
uvicorn mock_inference_server:app --host 0.0.0.0 --port 8000 --reload
```

另开一个终端：

```bash
cd web_app/vue_frontend
npm run dev
```

访问：

```text
http://localhost:5173
```

## 使用真实 Swin-Transformer 后端联调

```bash
cd web_app
python backend_server.py
```

另开一个终端：

```bash
cd web_app/vue_frontend
npm run dev
```

Vite 已配置 `/api` 代理到 `http://127.0.0.1:8000`。

## 构建生产版本

```bash
cd web_app/vue_frontend
npm run build
```

构建产物位于：

```text
web_app/vue_frontend/dist
```
