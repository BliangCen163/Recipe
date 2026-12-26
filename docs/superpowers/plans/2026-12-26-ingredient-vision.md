# 拍食材识别 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 给「剩菜盲盒」页新增拍照识别食材能力，识别结果回填并衔接既有 AI 生成菜谱链路。

**Architecture:** 前端 `wx.chooseMedia` 拍照/选图 → 压缩上传云存储 `ingredients-photos/` → 新云函数 `recognizeIngredients` 下载图片转 Base64 → 直调 CloudBase AI 网关视觉模型（hunyuan 路由，OpenAI 协议 `image_url` 块）→ 解析结构化 JSON 食材清单 → 前端结果面板确认 → 既有 `createAiTask('recipe')` 链路。纯逻辑抽到可单测模块，用 Node 内置 `node:test`（零新依赖）做 TDD。

**Tech Stack:** uni-app + Vue3 `<script setup>` + SCSS；微信云开发（云函数 + 云存储 + 云数据库）；CloudBase AI 网关；Node ≥18 `node:test`。

**Spec:** `docs/superpowers/specs/2026-12-26-ingredient-vision-design.md`（已批准：路线 A、拍食材优先、日限额 100 次/人/天）

## Global Constraints

- 密钥只在云函数环境变量，前端不落任何密钥；AI 仅走 CloudBase AI 网关。
- 不新增 npm 依赖：测试用 Node 内置 `node:test`；云函数依赖 `wx-server-sdk: ~2.6.3`（与现有函数一致）。
- 不修改 `unpackage/`、`RPD.md`、`DATABASE.md`。
- 日限额 **100 次/人/天**（`users.stats.visionDaily`）；前端图片 ≤1MB；云函数 Buffer 校验 ≤2MB。
- 网关参数：`temperature: 0.2`、`max_tokens: 300`；云函数内**不重试**（重试由前端按钮触发）。
- 云存储路径前缀 `ingredients-photos/`；fileID 必须匹配该前缀。
- 提交信息用仓库惯例（简短中文祈使句，`feat:` 前缀）。
- 验证手段：`node --check` + `node --test` + HBuilderX 编译 + 开发者工具/真机手测 + 云函数日志。

## Review Focus

1. 模型输出带 ```json 围栏或前后杂文 → `parseVisionResponse` 容错剥围栏/截取 JSON 区间。→ Task 2 测试。
2. 图片里没有食材 → 返回 `ingredients: []`（成功但空），前端专属文案「没认出食材」。→ Task 2 测试 + Task 5 手测。
3. 识别结果与用户已选/已自定义食材重复 → `mergeVisionIngredients` 去重、去空白。→ Task 4 测试。
4. fileID 越权（如 `avatars/...`、非字符串）→ `isAllowedPhotoFileId` 拒绝。→ Task 2 测试。
5. 日限额边界：当天 100 次耗尽拒绝、次日自动恢复 → `isWithinDailyLimit`。→ Task 2 测试。

---

### Task 1: Spike — 验证网关视觉模型可用（不提交任何产品代码）

**Files:**
- Create（不提交）: `ai-worker/scripts/spike-vision.js`
- 测试图片放 `ai-worker/spike-assets/`（不提交，可自拍或下载公开食材图）

**Interfaces:**
- Produces: 最终 model/provider 组合 + 实测耗时（回填本任务结果框，驱动 Task 3 的默认值）

- [ ] **Step 1: 准备一张含 3–5 种食材的 jpg**（自拍或 Wikimedia 公开图），存到 `ai-worker/spike-assets/`。

- [ ] **Step 2: 写 `spike-vision.js`**（不提交）：读 `process.env.CLOUDBASE_API_KEY`、`CLOUDBASE_ENV_ID`，POST `https://{envId}.api.tcloudbasegateway.com/v1/ai/hunyuan/v1/chat/completions`，请求体 `{model:'hunyuan-t1-vision-20250916', temperature:0.2, max_tokens:300, messages:[{role:'user', content:[{type:'text', text:<设计文档 6.5 提示词>},{type:'image_url', image_url:{url:<图片 base64 data URL>}}]}]}`，打印 statusCode、耗时 ms、完整 content。

- [ ] **Step 3: 运行验证**

Run（ai-worker 目录，Node 24）: `node --env-file=.env scripts/spike-vision.js "<图片绝对路径>"`
Expected: HTTP 200，content 含正确食材的 JSON，耗时 <8s。

- [ ] **Step 4: 若失败，回退试 `provider=cloudbase` + `model=glm-5.3-flash`** 重跑 Step 3，直到拿到可用组合。

- [ ] **Step 5: 把结论写入下方结果框并提交本计划文件；脚本与图片不提交。**

```bash
git add -- "docs/superpowers/plans/2026-12-26-ingredient-vision.md"
git commit -m "docs: 实施计划：记录视觉模型Spike结论" -- "docs/superpowers/plans/2026-12-26-ingredient-vision.md"
```

**Task 1 结果（2026-12-26 已执行）：** provider=`cloudbase`, model=`hy4-flash`, 单次耗时=1.7–5.2s（5 张真实食物照片实测），必须传 `thinking:{type:'disabled'}`（hy4-flash 默认开深度思考，否则 300 token 被推理耗尽、content 为空）；`max_tokens:300` 足够（实测 completion ≤67 token）。附带发现：① 旧 `.env` 的 `CLOUDBASE_API_KEY` 已失效，用户已更新为有效 key；② 该环境此前仅启用纯文本模型 `hunyuan-turbos-latest`，视觉模型由用户在控制台开启套餐抵扣后可用；③ 识别成本极低（压缩图 ≈366 prompt tokens/次）。

---

### Task 2: `vision-lib.js` 纯函数 + 单元测试（TDD）

**Files:**
- Create: `cloudfunctions/recognizeIngredients/vision-lib.js`（CommonJS，零外部依赖）
- Test: `tests/vision-lib.test.js`（CommonJS，`require('../cloudfunctions/recognizeIngredients/vision-lib.js')`）

**Interfaces:**
- Produces（Task 3/4 使用）:
  - `buildVisionPrompt(): string`
  - `parseVisionResponse(content: string): { ingredients: {name:string, amount:string}[] } | null`（合法 JSON 含空数组 → 对象；无法解析 → null）
  - `isAllowedPhotoFileId(fileID): boolean`（非字符串/空/不含 `/ingredients-photos/` → false）
  - `isImageBufferValid(buffer, maxBytes=2*1024*1024): boolean`
  - `isWithinDailyLimit(stats, dateKey: string, limit=100): boolean`（`stats = {visionDaily:{date,count}}`；无记录或 date≠dateKey → true；count<limit → true；否则 false）

- [ ] **Step 1: 写失败测试 `tests/vision-lib.test.js`**

断言用例（全部先 fail）：
```js
// parseVisionResponse
parse('```json\n{"ingredients":[{"name":"西红柿","amount":"3个"}]}\n```') // → 1 条
parse('前面杂文 {"ingredients":[]} 后面杂文')                        // → []
parse('完全不合法')                                                  // → null
parse('')                                                            // → null
// isAllowedPhotoFileId
isAllowedPhotoFileId('cloud://env.xx/ingredients-photos/u-1.jpg')    // true
isAllowedPhotoFileId('cloud://env.xx/avatars/u-1.jpg')               // false
isAllowedPhotoFileId(123) / isAllowedPhotoFileId('')                  // false
// isImageBufferValid
isImageBufferValid(Buffer.alloc(1024))                               // true
isImageBufferValid(Buffer.alloc(2*1024*1024 + 1))                    // false
isImageBufferValid(null)                                             // false
// isWithinDailyLimit
isWithinDailyLimit(undefined, '2026-12-26')                          // true
isWithinDailyLimit({visionDaily:{date:'2026-12-25',count:999}}, '2026-12-26') // true（跨日重置）
isWithinDailyLimit({visionDaily:{date:'2026-12-26',count:99}}, '2026-12-26')  // true
isWithinDailyLimit({visionDaily:{date:'2026-12-26',count:100}}, '2026-12-26') // false
// buildVisionPrompt
typeof buildVisionPrompt() === 'string' && buildVisionPrompt().includes('ingredients') && buildVisionPrompt().includes('JSON')
```

- [ ] **Step 2: 运行确认失败**

Run: `node --test tests/vision-lib.test.js`
Expected: FAIL（模块不存在 / 函数未定义）。

- [ ] **Step 3: 实现 `vision-lib.js`**

按 Interfaces 签名实现；`parseVisionResponse` 先剥 ```json 围栏，再取首个 `{` 到末个 `}` 区间 `JSON.parse`，失败返回 null；`buildVisionPrompt` 须包含设计文档 6.5 全部要点（只输出 JSON、`amount` 拿不准留空、优先国内常用名并参考四组常见食材词表、无食材输出 `{"ingredients":[]}`）。

- [ ] **Step 4: 运行确认通过**

Run: `node --test tests/vision-lib.test.js` 与 `node --check cloudfunctions/recognizeIngredients/vision-lib.js`
Expected: 全 PASS。

- [ ] **Step 5: 提交**

```bash
git add -- tests/vision-lib.test.js cloudfunctions/recognizeIngredients/vision-lib.js
git commit -m "feat: 新增食材识别纯函数模块与单元测试" -- tests/vision-lib.test.js cloudfunctions/recognizeIngredients/vision-lib.js
```

---

### Task 3: 云函数 `recognizeIngredients`

**Files:**
- Create: `cloudfunctions/recognizeIngredients/package.json`（`{"name":"recognizeIngredients","version":"1.0.0","main":"index.js","dependencies":{"wx-server-sdk":"~2.6.3"}}`）
- Create: `cloudfunctions/recognizeIngredients/index.js`

**Interfaces:**
- Consumes: Task 2 全部导出；网关调用模式照抄 `cloudfunctions/aiAssistant/index.js` 的 `httpPostJson`。
- Produces（前端 Task 4 依赖的契约）: `exports.main = async (event) => ...`
  - 入参 `{ fileID }`；返回 `{success:true, data:{ingredients:[{name,amount}]}}`（可为空数组）或 `{success:false, errorMessage}`
  - 错误文案：fileID 不合法→「fileID 不合法」；Buffer>2MB→「图片太大或格式不支持」；超日限额→「今天识别次数用完了，试试手动选择」；解析失败→「识别结果解析失败，请重试」；env 缺失→「服务未配置，请先手动选择」

- [ ] **Step 1: 写 `index.js`**

流程：`isAllowedPhotoFileId(event.fileID)` 拒绝 → `cloud.downloadFile({fileID})` → `isImageBufferValid(fileContent)` → `cloud.getWXContext().OPENID` 查 `users` 文档，`isWithinDailyLimit(stats, 今日 YYYY-MM-DD)` 拒绝 → Buffer 转 base64 data URL → POST 网关（env：`CLOUDBASE_API_KEY`、`CLOUDBASE_ENV_ID`/`TCB_ENV`、`CLOUDBASE_VISION_PROVIDER` 默认 **`cloudbase`**、`CLOUDBASE_VISION_MODEL` 默认 **`hy4-flash`**（Task 1 结论）、`CLOUDBASE_VISION_API_URL` 可选；请求体必含 `thinking:{type:'disabled'}`、`temperature:0.2`、`max_tokens:300`）→ `parseVisionResponse(content)` → 成功后 `users` 文档 `stats.visionDaily` 原子 `_.inc`（首次置 `{date,count:1}`，实现细节自由）→ 返回契约。云函数内不重试。

- [ ] **Step 2: 静态检查**

Run: `node --check cloudfunctions/recognizeIngredients/index.js`、`node --test tests/vision-lib.test.js`
Expected: 通过。

- [ ] **Step 3: 用户控制台部署（按此清单执行，阻塞项）**

1. 微信开发者工具：右键 `cloudfunctions/recognizeIngredients` → 上传并部署（云端安装依赖）。
2. 云开发控制台 → 云函数 → `recognizeIngredients` → 配置：
   - 环境变量：`CLOUDBASE_API_KEY`、`CLOUDBASE_ENV_ID`（与 `aiAssistant` 现网值一致）、`CLOUDBASE_VISION_PROVIDER`=`cloudbase`、`CLOUDBASE_VISION_MODEL`=`hy4-flash`（Task 1 结论）。
   - 超时时间：3s → **20s**。**依赖检查门**：若当前套餐不允许调超时，或控制台云端测试一次真实 fileID 的端到端耗时 >12s → **停止，转异步兜底（`ai_tasks`+`ai-worker` 视觉分支），本次不硬上同步方案**。
3. 控制台「云端测试」传真实 fileID（先经 Task 4 上传一张）验证返回契约。

- [ ] **Step 4: 提交**

```bash
git add -- cloudfunctions/recognizeIngredients/index.js cloudfunctions/recognizeIngredients/package.json
git commit -m "feat: 新增recognizeIngredients云函数" -- cloudfunctions/recognizeIngredients/index.js cloudfunctions/recognizeIngredients/package.json
```

---

### Task 4: `utils/ingredient-vision.js` + 单元测试（TDD）

**Files:**
- Create: `utils/ingredient-vision.js`（**CommonJS**，`module.exports`——便于 `node:test` 直测；uni-app 的 Vite 构建对 CJS 具名导出有完整互操作。零顶层导入，`wx`/`uni` 仅在函数体内使用）
- Test: `tests/ingredient-vision.test.js`

**Interfaces:**
- Produces（Task 5 使用）:
  - `recognizeIngredientsFromPhoto(): Promise<{success:boolean, ingredients:{name,amount}[]|[], errorMessage?:string}>` —— 内部：`uni.chooseMedia({count:1, mediaType:['image'], sizeType:['compressed'], sourceType:['album','camera']})` → 如文件 >1MB 则 `uni.compressImage({quality:60})` → `wx.cloud.uploadFile({cloudPath: buildPhotoCloudPath(uni.getStorageSync('openid'), Date.now())})` → `wx.cloud.callFunction({name:'recognizeIngredients', data:{fileID}})` → 归一化；任何异常返回 `{success:false, errorMessage:<可读文案>}`
  - `mergeVisionIngredients(customList: string[], visionList: {name,amount}[]): string[]` —— 自定义在前、识别结果 name 去重去空白后追加
  - `buildPhotoCloudPath(openid: string, ts: number): string` —— `ingredients-photos/${openid || 'anon'}-${ts}.jpg`

- [ ] **Step 1: 写失败测试 `tests/ingredient-vision.test.js`**

```js
// mergeVisionIngredients
mergeVisionIngredients(['鸡蛋'], [{name:'西红柿',amount:'3个'}])            // ['鸡蛋','西红柿']
mergeVisionIngredients(['西红柿'], [{name:'西红柿',amount:''}])             // ['西红柿']（去重）
mergeVisionIngredients([], [{name:' 土豆 '}])                               // ['土豆']
mergeVisionIngredients(['鸡蛋'], [])                                        // ['鸡蛋']
// buildPhotoCloudPath
buildPhotoCloudPath('abc', 1700000000000)   // 'ingredients-photos/abc-1700000000000.jpg'
buildPhotoCloudPath('', 1)                  // 'ingredients-photos/anon-1.jpg'
```

- [ ] **Step 2: 运行确认失败**

Run: `node --test tests/ingredient-vision.test.js`
Expected: FAIL。

- [ ] **Step 3: 实现 `utils/ingredient-vision.js`**（按 Interfaces 签名）

- [ ] **Step 4: 运行确认通过**

Run: `node --test tests/ingredient-vision.test.js`、`node --check utils/ingredient-vision.js`
Expected: 全 PASS。

- [ ] **Step 5: 提交**

```bash
git add -- tests/ingredient-vision.test.js utils/ingredient-vision.js
git commit -m "feat: 新增前端拍照识别工具函数与单元测试" -- tests/ingredient-vision.test.js utils/ingredient-vision.js
```

---

### Task 5: 「剩菜盲盒」页集成

**Files:**
- Modify: `pages/fridge/index.vue`

**Interfaces:**
- Consumes: Task 4 的 `recognizeIngredientsFromPhoto` / `mergeVisionIngredients`；Task 3 云函数契约。
- Produces: 页面新增交互（无新导出）。

- [ ] **Step 1: 改 `pages/fridge/index.vue`**

1. 「补充食材」面板文案「没有找到？自己补充或者拍一张」下方加「拍照识别」按钮。
2. 新增状态 `recognizing` / `visionResult`（`{name,amount}[]`）/ `visionError`（string）。
3. 点按钮：`recognizing=true` → `recognizeIngredientsFromPhoto()` → 成功置 `visionResult`（`ingredients`），失败置 `visionError`；`recognizing` 期间按钮禁用。
4. 结果面板（`recognizing` 或 `visionResult.length` 或 `visionError` 时展示）：识别中文案「正在看图里的食材…」；成功列 chips（`name × amount`，amount 空则只显示 name），每条 × 可单删；底部「全部加入」→ `customIngredients = mergeVisionIngredients(customIngredients.value, visionResult.value)` 后清空 `visionResult`；快捷按钮「直接用这些食材生成菜谱」→ 与 `startMatch` 同一跳转、参数用 `visionResult` 的 name 数组；失败显 `visionError` + 「重试」按钮 + 「也可以手动选择」提示。
5. 空结果（`ingredients:[]`）→ 文案「没认出食材，换个角度再拍或手动选」。
6. 样式沿用 SCSS 令牌与现有 `.tag`/`.panel` 体系。

- [ ] **Step 2: 编译验证**

HBuilderX → 运行到微信开发者工具。
Expected: 编译通过、页面正常渲染、无 console 报错。

- [ ] **Step 3: 开发者工具 + 真机手测清单**

1. 拍照与相册选图均能触发识别；识别中按钮禁用。
2. 拍 3–5 种食材：结果正确；可单删、全部加入；与已选/自定义食材去重。
3. 「直接用这些食材生成菜谱」到达详情页并创建 AI 任务。
4. 拍非食材图 → 空结果文案；断网/网关失败 → 失败文案 + 手动选择可用。
5. 日限额文案（临时把云函数 limit 改小模拟）。
6. 记录 3 次端到端识别时长，均 <12s。

- [ ] **Step 4: 提交**

```bash
git add -- pages/fridge/index.vue
git commit -m "feat: 剩菜盲盒页接入拍照识别食材" -- pages/fridge/index.vue
```

---

### Task 6: 隐私合规开关与指引配置

**Files:**
- Modify: `manifest.json`（`mp-weixin` 节点加 `"__usePrivacyCheck__": true`）

- [ ] **Step 1: 改 `manifest.json`**，HBuilderX 编译确认该字段透传进 `unpackage/dist/dev/mp-weixin/app.json`（检查编译产物即可，产物本身不提交）。

- [ ] **Step 2: 用户小程序后台清单（按此执行）**

mp 后台 → 设置 → 服务内容声明 → 用户隐私保护指引：勾选**摄像头**、**相册（选中的照片或视频）**、**用户头像与昵称信息**；用途描述写「用于识别图中食材以生成菜谱」。具体勾选项以控制台最新列表为准。

- [ ] **Step 3: 回归验证**

开发者工具 + 真机：首次 `chooseMedia` 出现隐私弹窗，同意后识别可用；拒绝后按钮可重试且手动选择不受影响；`pages/user/profile/index.vue` 头像/昵称流程无回归。

- [ ] **Step 4: 提交**

```bash
git add -- manifest.json
git commit -m "feat: 小程序开启隐私检查" -- manifest.json
```

---

## 执行顺序与依赖

Task 1（Spike，无依赖）→ Task 2 → Task 3（需用户控制台，含依赖检查门）→ Task 4 → Task 5 → Task 6（需用户后台）。Task 3 的依赖检查门若失败：停止执行，回到设计文档走异步兜底方案重新规划。
