# 拍食材识别 + AI 生成菜谱联动 — 设计文档

- 状态：已批准（2026-12-26 用户批准；日限额按用户要求定为 100 次/人/天）
- 日期：2026-12-26
- 范围：微信小程序「404菜谱」（aicaipu）

## 1. 意图与背景

用户想给小程序增加「图片识别」与「AI 生成菜谱」两项能力。经讨论确定：采用**多模态大模型路线（路线 A）**，且**优先做「拍食材」场景**——用户拍一张食材照片，小程序识别出食材清单，回填到「剩菜盲盒」流程，进而用现有 AI 链路生成菜谱。

项目现状（已核实源码）：

- AI 生成菜谱链路已存在：`createAiTask('recipe', {ingredients})` → `ai_tasks` → 本地 `ai-worker` 轮询 → CloudBase AI 网关（`https://{env}.api.tcloudbasegateway.com/v1/ai/{provider}/v1/chat/completions`）→ `recipes` → 前端 `waitForAiTask` 轮询取结果。本次无需重建，只需「识别 → 生成」衔接。
- `pages/fridge/index.vue`：手动勾选食材（`ingredientGroups` 四组词表）+ 自定义食材（`customIngredients`），`startMatch()` 用 `?ingredients=` JSON 跳转 `recipe-detail` 生成菜谱。该页第 40 行文案「自己补充或者拍一张」暗示过拍照入口，但按钮已随本地模型清理移除。
- `cloudfunctions/aiAssistant/index.js`：已有网关调用样板（`Bearer ${CLOUDBASE_API_KEY}`、env 配置、错误处理），新云函数可复用同一模式。
- `pages/user/profile/index.vue`：已有 `wx.cloud.uploadFile` → fileID → 云函数下载处理的成熟上传模式。

调研结论（2026-12-26，来源见文末）：

- CloudBase AI 网关官方支持多模态理解：OpenAI Chat Completions 协议的 `messages[n].content` 支持 `{type:"image_url", image_url:{url}}` 块，url 可为公网 URL 或 Base64 data URL（≤5MB）。可用视觉模型包括 `hunyuan-t1-vision-20250916`、`hy4-flash`、`glm-5.3-flash` 等。
- 小程序端 `wx.chooseMedia` 属隐私接口（相册/摄像头），提审前必须在 mp 后台配置「用户隐私保护指引」，否则无法过审。
- 专门的菜品识别 CV API（腾讯云 DetectDish 类）官方现状存疑；通用「图像标签」需另接供应商。多模态大模型是当前最稳路线。

## 2. 目标 / 非目标 / 反目标

### 目标

1. 「剩菜盲盒」页新增「拍照识别」入口：拍/选一张食材照片 → 识别出食材清单 → 用户确认后进入既有「开始 AI 智能匹配」流程。
2. 识别结果用户可增删改（识别不是最终答案，用户说了算）。
3. 识别失败/超时/识别不出时有明确降级提示，手动选择始终可用。
4. 隐私合规：拍照/选图、头像昵称能力的隐私指引配置到位，为将来提审打好基础（本次验收终点是开发自测跑通，提审列入后续任务）。

### 非目标（本次不做）

- 拍「成品菜」识别菜名（路线 A 架构后续可扩展，本次不含）。
- 拍纸质菜谱 / 截图做 OCR 转电子菜谱。
- AI 生成菜谱的流式输出、`ai-worker` 云端化（见 §8 路线图，独立阶段）。
- 恢复已删除的本地 Ollama / openai_compatible / 旧识别代码。

### 反目标（做成这样就算失败）

- 引入新供应商、新密钥，破坏「一个网关、一套计费」的现状。
- 识别结果直接覆盖用户已选食材，或未经确认就跳转生成。
- 成本失控：识别无限调用、图片不压缩直传原图。
- 为过审而伪造隐私声明；或开了 `__usePrivacyCheck__` 却不处理弹窗，导致头像昵称功能回归。

## 3. 约束

- 平台：微信小程序（uni-app + Vue3 `<script setup>` + SCSS），基础库 3.15.2。
- 后端：微信云开发（云函数 + 云存储 + 云数据库），AI 仅走 CloudBase AI 网关。
- 密钥只在云函数环境变量；前端不落任何密钥。
- 云函数默认超时 3s，需在控制台为识别函数调高（视觉识别通常 3–10s）。
- `unpackage/` 是编译产物不手改；源码改动限于根配置、`pages/`、`components/`、`cloudfunctions/`、`utils/`、`stores/`。
- 不修改 `RPD.md` / `DATABASE.md`（参考文档，非变更日志）。
- 仓库无自动化测试框架；验证靠 `node --check`、HBuilderX 编译、开发者工具/真机手测、云函数日志。

## 4. 候选方案与选择

| 方案 | 做法 | 优点 | 代价 | 结论 |
| --- | --- | --- | --- | --- |
| A. 多模态大模型 | 云存储传图 → 云函数下载转 Base64 → 网关 `image_url` + 提示词 → 结构化 JSON | 零新增供应商/密钥；拍菜/拍食材/OCR 未来都能扩；与现有 AI 同一计费体系 | 按 token 计费；需冒烟验证 vision 模型可用性 | **选定** |
| B. 腾讯云图像标签 API | 云函数内调 `DetectLabel`，标签映射到 fridge 词表 | 按次计费、月免 1000 次、快 | 只返回标签、认不出具体菜名；新增供应商/密钥 | 否决（限场景+加供应商） |
| C. A+B 混合 | 标签做粗识别、多模态做兜底 | 能力与成本兼顾 | 两套逻辑，复杂度最高 | 否决（MVP 过度设计） |

用户已确认：路线 A + 「拍食材」优先。

## 5. 总体设计

```text
用户点「拍照识别」
  → wx.chooseMedia（拍照/相册，sizeType: compressed）
  → wx.compressImage（如超限，目标 ≤1MB）
  → wx.cloud.uploadFile → ingredients-photos/<openid>-<ts>.jpg → fileID
  → wx.cloud.callFunction('recognizeIngredients', { fileID })
      云函数：
        cloud.downloadFile(fileID) → Buffer → base64 data URL
        → POST 网关 chat/completions（视觉模型 + 结构化提示词）
        → 解析 choices[0].message.content 中的 JSON → { ingredients:[{name, amount}] }
        → 记日限额（users.stats.visionDaily）
  → 前端「识别结果」面板：候选 chips（可单个删）＋「全部加入」按钮
  → 加入 → 回填 customIngredients（用户仍可删改）
  → 既有 startMatch() → recipe-detail?ingredients=… → createAiTask('recipe')
```

识别结果**只进 `customIngredients`**，不进 `selectedIngredients`：两数组语义分明（勾选 = 用户手动选，自定义 = 输入/识别所得），且「已选食材」面板的删除逻辑已同时覆盖两者，无需改 `toggleSelectedIngredient`。

## 6. 详细设计

### 6.1 前端：`pages/fridge/index.vue`

- 「补充食材」面板内，文案「没有找到？自己补充或者拍一张」下方新增「拍照识别」按钮（相机图标 + 文字）。
- 新增状态：`recognizing`（识别中，按钮 loading + 禁用重复点击）、`visionResult`（识别结果数组）、`visionError`（错误文案）。
- 识别结果面板（`recognizing` 或 `visionResult` 非空时展示）：
  - 识别中：骨架提示「正在看图里的食材…」。
  - 成功：标题「识别到这些食材」，chips 逐条展示 `name`（含数量时展示 `name × amount`），每条带 × 可删；底部「全部加入」按钮 → 合并进 `customIngredients`（走既有 `dedupeIngredients`），清空 `visionResult`。
  - 失败：错误文案 + 「重试」按钮 + 提示「也可以手动选择」。
- 识别入口与已有手动流程完全并行，不改变现有交互。

### 6.2 新工具：`utils/ingredient-vision.js`

页面保持薄，拍照/上传/调用封装为工具函数：

- `recognizeIngredientsFromPhoto()`：chooseMedia（count 1、compressed）→ 可选压缩 → uploadFile（cloudPath 见 §7）→ callFunction `recognizeIngredients` → 归一化返回 `{ success, ingredients, errorMessage }`。
- `mergeVisionIngredients(customList, visionList)`：复用去重逻辑合并（与 `addCustomIngredient` 同规则）。
- 不硬编码 openid：cloudPath 由函数内从 `userStore.openid` 或时间戳生成，缺 openid 时降级为 `anon-<ts>`。

### 6.3 新云函数：`cloudfunctions/recognizeIngredients/`

- `package.json` 依赖 `wx-server-sdk`（与现有云函数一致）。
- 入参：`{ fileID }`。校验：fileID 非空、前缀必须是 `ingredients-photos/`（防越权访问其他存储路径，如他人头像）。
- 流程：`cloud.downloadFile({fileID})` → `fileContent` 转 base64 → data URL → 调网关（模式照抄 `aiAssistant/index.js` 的 `httpPostJson`）→ 解析 → 写限额 → 返回。
- 环境变量（在云函数控制台配置）：
  - `CLOUDBASE_API_KEY`、`CLOUDBASE_ENV_ID`（或 `TCB_ENV`）：复用现有。
  - `CLOUDBASE_VISION_PROVIDER`（默认 `hunyuan`）、`CLOUDBASE_VISION_MODEL`（默认 `hunyuan-t1-vision-20250916`）：视觉模型路由与模型名。
  - `CLOUDBASE_VISION_API_URL`（可选）：默认拼网关 URL，`/v1/ai/{provider}/v1/chat/completions`。
- **超时**：控制台把本函数超时从默认 3s 调到 20s（部署清单步骤）。**依赖检查（Phase 2 部署时必做）**：若当前环境套餐不允许调整超时/内存（CloudBase 免费个人版不支持此类调整），或真机实测识别端到端时长 >12s，则**切换为异步兜底方案**——识别请求写入 `ai_tasks`（扩展新 type，复用现有集合），由既有 `ai-worker` 增加视觉分支处理后回写结果，前端复用 `waitForAiTask` 轮询（交互文案改为「已提交，正在识别…」）。同步方案只有在检查通过时才是最终形态。
- 返回：`{ success:true, data:{ ingredients:[{name, amount}] } }` 或 `{ success:false, errorMessage }`；「没认出食材」返回 `success:true, data:{ ingredients:[] }` + 前端专属文案。

### 6.4 网关调用与模型

- 请求体：`messages = [{role:'user', content:[{type:'text',text:提示词},{type:'image_url',image_url:{url:dataUrl}}]}]`，`temperature: 0.2`（JSON 输出要稳定）、`max_tokens: 300`（食材清单很短，收紧输出以压时长）。
- 单次调用总时长预算 ≤10s：图片 ≤1MB（6.8）、不重试（6.5）、输出收紧。原因：`wx.cloud.callFunction` 客户端侧社区实测存在约 15s 超时上限（官方未文档化），要给上传+调用+解析留余量。Phase 3 真机实测记录端到端时长作为验收数据。
- 模型策略：默认 `hunyuan-t1-vision-20250916`（hunyuan 路由，与现有 provider 一致）；若 Spike 发现该路由不支持 vision，回退 `provider=cloudbase` + `glm-5.3-flash`。最终选择由 §8 Phase 1 Spike 决定，写死在云函数默认值里。
- 若网关支持 `response_format:{type:'json_object'}` 则启用；不支持则靠提示词约束 + 解析兜底（见 6.5）。

### 6.5 提示词与结果解析

提示词要点（具体措辞由实现者定稿，但必须包含）：

- 任务：识别图中所有食材，忽略非食材物体与背景。
- 输出：仅输出 JSON，形如 `{"ingredients":[{"name":"西红柿","amount":"3个"}]}`；`amount` 拿不准时留空字符串。
- 名称规范：优先使用国内常用名（如「西红柿」而非「番茄」），并尽量映射到小程序常见食材词表（肉类蛋白/蔬菜菌菇/主食碳水/调味基础四组）。
- 图里没有食材时输出 `{"ingredients":[]}`。

解析兜底（实现者自由度）：`content` 可能带 ```json 围栏或前后杂文 → 先剥围栏，再取首个 `{` 到末个 `}` 区间 JSON.parse。**云函数内不重试**（重试一次会让单次调用时长翻倍，逼近客户端 15s 上限）；解析失败直接 `success:false`，前端展示「重试」按钮，由用户点击重试走完整流程。

### 6.6 与 AI 生成菜谱的联动

本次**不改** `createAiTask` / `ai-worker` / `recipe-detail`：识别结果进入 `customIngredients` 后，用户点「开始 AI 智能匹配」即走既有 `startMatch()` → `recipe-detail?ingredients=` → `createAiTask('recipe')` 链路。识别结果面板再加一个快捷按钮「直接用这些食材生成菜谱」，等价于把当前识别结果一键跳转同一链接（复用 `startMatch` 的跳转逻辑，参数改为识别结果数组）。后端零改动。

### 6.7 隐私合规（必须项）

1. mp 后台 →「设置 → 服务内容声明 → 用户隐私保护指引」勾选：**摄像头**、**相册（选中的照片或视频）**、**用户头像与昵称信息**（`chooseAvatar` / `nickname` input 能力）。具体 key 以控制台最新列表为准。
2. `manifest.json` 的 `mp-weixin` 节点加 `"__usePrivacyCheck__": true`（编译后落 app.json），并按官方机制处理隐私弹窗（默认弹窗即可；不自定义）。
3. 回归风险：开启隐私检查后，`pages/user/profile/index.vue` 的头像/昵称能力也纳入隐私协议管辖，需在开发者工具 + 真机各测一遍（弹窗出现、同意后可用、拒绝后降级提示）。
4. 识别图片用途在隐私指引中说明：「用于识别图中食材以生成菜谱」。

### 6.8 成本控制与限流

- 图片压缩：chooseMedia `sizeType:['compressed']`；云函数侧再校验下载 Buffer ≤2MB，超限直接报错提示重拍。
- 服务端日限额：云函数内 `users` 集合 `stats.visionDaily = { date:'YYYY-MM-DD', count }` 原子 `_.inc`（当日 key 首次置 1），默认 **100 次/人/天**，超限返回专属文案「今天识别次数用完了，试试手动选择」。限额值放云函数常量，后续可改环境变量。
- 前端节流：`recognizing` 期间禁用按钮，防连点。
- 账单预期（量级估算，以控制台实际计费为准）：单次识别输入约 600–1500 token（压缩图）+ 输出约 100–300 token；100 次/人/天上限 + 课程项目量级下，月度成本应仍可控。AI 菜谱生成走既有链路，本次不新增其成本结构。

### 6.9 错误处理与降级

| 场景 | 处理 |
| --- | --- |
| 未配置 API Key / 环境变量 | 云函数返回明确 errorMessage，前端展示「服务未配置，请先手动选择」 |
| 网关超时 / 5xx | 前端「识别失败，重试」；云函数不重试图片识别（控制成本） |
| JSON 解析失败 | 云函数内不重试，直接返回 errorMessage；前端提供「重试」按钮由用户重发 |
| 图片过大 / 非图片 | 上传前压缩 + 云函数 Buffer 校验，报「图片太大或格式不支持」 |
| 没认出食材 | `ingredients:[]` + 专属文案「没认出食材，换个角度再拍或手动选」 |
| 日限额用尽 | 专属文案见 6.8 |

## 7. 数据与存储

- 云存储新目录：`ingredients-photos/<openid>-<ts>.jpg`（识别用图，保留以便排查与后续「重新识别」复用；自动清理列为后续项）。
- 数据库：`users` 文档新增 `stats.visionDaily` 字段（沿用既有 `stats` 结构，与 `favoriteCount/historyCount` 并列）。无新集合。
- 识别结果不入库（一次性交互，用户确认后食材进入后续既有链路）。

## 8. 分阶段实施计划

| 阶段 | 内容 | 产出 / 通过标准 |
| --- | --- | --- |
| **Phase 1：Spike 冒烟** | 用 `ai-worker/.env` 里现成的 `CLOUDBASE_API_KEY` 写一次性脚本直调网关：一张压缩食材图 + `image_url` data URL + JSON 提示词，验证 `hunyuan-t1-vision-20250916` 在 hunyuan 路由可用；不可用则试 `cloudbase` 路由 + `glm-5.3-flash`。**不提交任何产品代码**；纯代码环境可执行（若本地 key 已失效/属旧环境，则需持控制台者提供当前 key） | 返回 200 且 JSON 含正确食材；确定最终 model/provider 组合 |
| **Phase 2：核心开发 + 部署** | 新云函数 `recognizeIngredients` + `utils/ingredient-vision.js` + fridge 页 UI；**控制台人工步骤（需账号权限）**：部署函数、配 env（`CLOUDBASE_API_KEY` 等）、调超时 20s；执行 §6.3 依赖检查，不通过则转异步兜底 | `node --check` 通过；HBuilderX 编译通过；控制台配置完成且超时可行 |
| **Phase 3：联调验证** | 开发者工具 + 真机：拍照/选图 → 识别成功/空结果/失败/超限 → 加入食材 → 生成菜谱全链路；隐私弹窗（含 profile 页回归）；记录端到端识别时长 | 见 §9 验收清单 |
| **Phase 4：合规配置收尾** | 后台隐私指引勾选 + `__usePrivacyCheck__` + 真机/体验版全链路复测；提审材料（隐私说明截图、测试账号）顺手备齐但**不提交**，提审列为后续任务 | 配置完成；§9 自测验收全部通过 |

后续路线图（独立阶段，本次不实现）：

- AI 生成菜谱流式输出：`wx.cloud.extend.AI.createModel('cloudbase').streamText()` 或 `wx.request enableChunked`，改掉轮询转圈体验。
- `ai-worker` 云端化：云托管 / 常驻云函数 + 租约（lease）+ 指数退避重试 + 结果缓存，摆脱本地进程。
- 拍「成品菜」识别菜名：同一云函数换提示词 + 菜谱库搜索匹配（路线 A 的自然扩展）。

## 9. 验证方式

验收清单（Phase 3 逐项过）：

1. 真机拍照与相册选图均能触发识别；`recognizing` 期间按钮禁用。
2. 拍 3–5 种常见食材：识别结果与实际一致率可接受；可单删、可全部加入；加入后与已选手动食材正确去重。
3. 识别结果快捷按钮「直接用这些食材生成菜谱」能到达详情页并创建 AI 任务。
4. 拍非食材图 → 「没认出食材」文案；断网关掉 → 失败降级 + 手动选择仍可用。
5. 日限额触发 → 专属文案；次日恢复。
6. 隐私弹窗：首次 chooseMedia 出现；同意/拒绝路径正确；profile 页头像昵称无回归。
7. 云函数日志无未捕获异常；限流计数正确写入 `users.stats.visionDaily`。
8. 静态检查：`node --check`（云函数 + utils 新文件）、模板/script 平衡、HBuilderX 无编译错误。
9. 真机记录 3 次端到端识别时长（点击识别 → 结果面板出现），确认均 <12s；任一超过则启动 §6.3 异步兜底评估。

## 10. 留给实现者的自由度

- 提示词具体措辞、错误文案细节、按钮/面板视觉样式（沿用 SCSS 设计令牌与现有 `.tag` 体系）。
- JSON 解析兜底的实现细节（围栏剥离、区间截取）。
- 日限额默认 100 次的具体读取/写入实现（遵循 6.8 的语义即可）。
- `ingredients-photos/` 目录是否需要删除已完成识别的图（默认保留）。

## 11. 修订记录（builder check 后）

评审提出三个问题，其中两个由本修订消解（作者裁定，非用户决定）：

1. 云函数超时是否可调、客户端是否有 ~15s 上限——修订为**不依赖答案**：单次调用时长预算 ≤10s（`max_tokens: 300`、图 ≤1MB、云函数内不重试、重试移到前端）；§6.3 增加部署期依赖检查 + 异步兜底（复用 `ai_tasks`/`ai-worker`）作为检查失败时的切换方案；§9 增加真机时长验收项。
2. Spike 的密钥来源——明确用 `ai-worker/.env` 现成 key，纯代码环境可执行，失效时向持控制台者索取。

用户已拍板（2026-12-26）：

- 云开发控制台 / 小程序后台由**用户本人按清单操作**（我提供逐步清单，用户执行）。
- 本次目标是**开发自测跑通**，提审以后再说 → Phase 4 改为「合规配置收尾」，提审材料备齐但不提交。
- **日限额定为 100 次/人/天**（原草案 20 次，用户批准时上调；账单预期相应放宽）。

## 附：参考来源

- CloudBase 多模态理解：https://docs.cloudbase.net/ai/model/multimodal
- CloudBase 可用模型列表：https://docs.cloudbase.net/ai/available-models
- 微信小程序用户隐私保护指引：https://developers.weixin.qq.com/miniprogram/dev/framework/user-privacy/miniprogram-intro.html
- 微信小程序大模型接入 / 流式输出（路线图用）：https://developers.weixin.qq.com/miniprogram/dev/wxcloudservice/wxcloud/guide/ai/IntegratingLLM/StreamOutput.html
