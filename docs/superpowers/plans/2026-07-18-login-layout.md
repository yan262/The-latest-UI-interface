# Login Layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让登录页在宽屏下充分利用视口，并采用用户提供的阴道镜设备图片与稳定的左下标题布局。

**Architecture:** 保持现有 `LoginView.vue` 登录行为不变，将主视觉图片作为 Vite 本地资源导入并由语义化图片元素渲染。CSS 使用全宽盒模型、46/54 桌面网格和现有移动端断点完成响应式布局。

**Tech Stack:** Vue 3、Element Plus、Vite、Vitest、CSS Grid

## Global Constraints

- 桌面端外边距固定为 24px。
- 左右区域比例为 46% / 54%。
- 标题必须完整显示且不得贴边或溢出。
- 不修改登录校验、角色选择或提交逻辑。

---

### Task 1: 登录页主视觉与全宽布局

**Files:**
- Create: `web_app/vue_frontend/src/assets/colposcope-login.png`
- Modify: `web_app/vue_frontend/src/views/LoginView.vue`
- Test: `web_app/vue_frontend/src/views/LoginView.test.js`

**Interfaces:**
- Consumes: 用户提供的 PNG 图片资源。
- Produces: `.login-hero-image` 主视觉元素和保持现有事件接口的 `LoginView`。

- [x] **Step 1: Write the failing test**

在 `LoginView.test.js` 中断言 `.login-hero-image` 的替代文本以及标题内容。

- [x] **Step 2: Run test to verify it fails**

Run: `npm.cmd test -- --run src/views/LoginView.test.js`
Expected: FAIL because `.login-hero-image` does not exist.

- [x] **Step 3: Write minimal implementation**

复制用户图片到本地资源目录，在 `LoginView.vue` 导入并渲染；将页面改为 `border-box` 全宽布局、46/54 网格，并重新设置标题安全位置。

- [x] **Step 4: Run focused tests and build**

Run: `npm.cmd test -- --run src/views/LoginView.test.js src/App.login-smoke.test.js`
Expected: all tests PASS.

Run: `npm.cmd run build`
Expected: exit code 0.
