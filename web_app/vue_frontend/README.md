# ColpoScreen 宫颈癌阴道镜 AI 筛查前端

Vue3 + Element Plus + Tailwind CSS + ECharts 前端工程，配套 FastAPI 推理服务和 Swin-Transformer 多图患者二分类模型。

## 演示账号

- 医护用户：`doctor / 123456`
- 系统管理员：`admin / 123456`

用户管理页允许修改演示账号名称。登录校验会读取浏览器本地用户目录，所以改名后的启用账号仍可使用 `123456` 登录。

## 功能地图

- 医护工作台：筛查量、异常率、待随访、近期记录和快捷入口。
- AI 智能筛查：患者信息、3-4 张阴道镜图像上传、预览、推理、ECharts 概率图、TXT 导出。
- 我的筛查记录：筛选、分页、详情抽屉、导出、删除和清空。
- 患者档案管理：新增、编辑、删除、详情、关联筛查记录和筛查预填。
- 管理数据总览：管理员指标、模型健康、近期审计和角色分布。
- 用户管理：筛选、分页、新增/编辑、启停、重置密码演示。
- AI 模型配置：模型名称、版本、异常阈值、3-4 图像限制、服务状态。
- 系统日志：关键词、模块、状态、日期筛选和详情抽屉。
- 个人中心：资料维护、演示密码反馈、主题偏好。

## 后端接口

`POST /api/predict`

```http
Content-Type: multipart/form-data

files: image1.jpg
files: image2.jpg
files: image3.jpg
```

```json
{
  "prediction": 1,
  "prediction_label": "Abnormal",
  "normal_prob": 0.23,
  "abnormal_prob": 0.77,
  "inference_time": 1.35,
  "num_images": 4
}
```

`GET /api/model_info`

```json
{
  "status": "ok",
  "model": "Swin-Transformer Multi-Image",
  "version": "v1.0.0",
  "message": "模型服务响应正常"
}
```

## 启动前端

```bash
cd web_app/vue_frontend
npm install
npm run dev
```

默认访问 `http://localhost:5173`。如果端口被占用，Vite 会自动切换到下一个可用端口。

当前开发分支位于独立 worktree：

```text
E:\My_dataset\cervical_screening_project\.worktrees\frontend-logic-optimization
```

如果你在主目录运行旧前端，看不到本分支改动；请进入上面的 worktree 或等合并后再从主目录启动。

## 启动真实后端

```bash
cd web_app
python backend_server.py
```

前端 Vite 代理会把 `/api` 转发到 `http://127.0.0.1:8000`。

## 启动 mock 后端

```bash
cd web_app
pip install fastapi uvicorn python-multipart pydantic
uvicorn mock_inference_server:app --host 0.0.0.0 --port 8000 --reload
```

mock 服务用于没有真实 PyTorch 推理模型时联调页面上传、推理 loading、结果展示和历史记录。

## 清空本地演示数据

本前端使用浏览器 `localStorage` 保存演示数据，键名前缀为 `colposcreen:`。需要恢复初始演示数据时，可在浏览器控制台执行：

```js
Object.keys(localStorage)
  .filter((key) => key.startsWith('colposcreen:'))
  .forEach((key) => localStorage.removeItem(key))
location.reload()
```

## 构建与测试

```bash
cd web_app/vue_frontend
npm.cmd test -- --run
npm.cmd run build
```

Windows PowerShell 若禁止 `npm.ps1`，请使用 `npm.cmd`。生产构建可能显示 Vite/Rollup 的第三方 pure-annotation 和大 chunk 提示，目前不阻断运行。
