# AI Worker

鏈湴寮傛 AI Worker锛岃礋璐ｆ秷璐?`ai_tasks` 闆嗗悎涓殑浠诲姟锛岃皟鐢?CloudBase AI 缃戝叧鐢熸垚鑿滆氨锛屽苟灏嗙粨鏋滃啓鍥?`recipes` 涓?`ai_tasks.resultRefs`銆?
鏀寔鐨勪换鍔＄被鍨嬶細`recipe`锛堝崟閬撹彍璋憋級銆乣meal_plan`锛堜竴妗岃彍鍗曪級銆?
## 蹇呭～鐜鍙橀噺

```text
CLOUDBASE_ENV_ID=cloud1-xxxx
CLOUDBASE_SECRET_ID=浣犵殑 SecretId
CLOUDBASE_SECRET_KEY=浣犵殑 SecretKey
CLOUDBASE_API_KEY=CloudBase AI 缃戝叧鐨?API Key
```

`CLOUDBASE_AI_PROVIDER`锛堥粯璁?`hunyuan`锛変笌 `CLOUDBASE_MODEL`锛堥粯璁?`hunyuan-turbos-latest`锛夊彲鎸夐渶瑕嗙洊锛沗CLOUDBASE_API_URL` 鍙粫杩囪嚜鍔ㄦ嫾鎺ョ殑缃戝叧鍦板潃銆?
## 鎺ㄧ悊鍙傛暟

```text
AI_TEMPERATURE=0.2
AI_MIN_P=0.05
AI_TOP_P=0.85
AI_TOP_K=40
AI_REPEAT_PENALTY=1.1
AI_NUM_PREDICT=1200
```

## .env 鏂囦欢

`ai-worker` 鍚姩鏃朵細鑷姩璇诲彇褰撳墠鐩綍涓嬬殑锛?
```text
.env
.env.local
```

浼樺厛绾ц鍒欙細

- 宸茬粡瀛樺湪鐨勭郴缁熺幆澧冨彉閲忎紭鍏?- `.env` 鍏舵
- `.env.local` 鍙ˉ鍏呭皻鏈缃殑鍙橀噺

鎶婄湡瀹炲€煎啓杩?`.env` 鍚庢墽琛岋細

```text
npm start
```

## 鍚姩

```text
cd ai-worker
npm start
```

## 鍙€?Worker 鍙傛暟

```text
WORKER_POLL_INTERVAL_MS=3000
WORKER_STALE_TIMEOUT_MS=600000
WORKER_MAX_ATTEMPTS=3
```

## 鐢熷浘閰嶅浘锛堝彲閫夊寮猴級
- 妯″瀷锛歨y-image-v3.5-preview锛坈loudbase 璺敱锛夛紝闇€鍦ㄦ帶鍒跺彴寮€鍚妯″瀷鐨勫椁愭姷鎵?- 鐜鍙橀噺锛欰I_IMAGE_ENABLED锛堥粯璁?true锛夈€丄I_IMAGE_SIZE锛堥粯璁?1024x1024锛夈€丄I_IMAGE_MAX_MEAL_PLAN锛堝椁愮敓鍥炬暟閲忎笂闄愶紝榛樿 3锛?- 鐢熷浘澶辫触涓嶉樆濉炶彍璋变繚瀛橈紙cover 鐣欑┖锛屽墠绔崰浣嶏級
- 渚濊禆瑕佹眰锛欯cloudbase/node-sdk >= 3.18.3 涓斿瓙渚濊禆 @cloudbase/ai >= 2.32.0

## 云托管部署
1. Dockerfile 已在仓库（node:22-alpine，端口 80（或环境变量 PORT 覆盖），健康检查 /health）
2. 部署方式二选一：控制台新建服务（Web 服务，端口 80（或环境变量 PORT 覆盖），构建目录 ai-worker，可绑定 Gitee 仓库自动构建）或本地 	cb cloudrun deploy`n3. 控制台配置环境变量：CLOUDBASE_ENV_ID、CLOUDBASE_API_KEY、CLOUDBASE_SECRET_ID、CLOUDBASE_SECRET_KEY（容器未注入平台凭证时必填）、CLOUDBASE_AI_PROVIDER=cloudbase、CLOUDBASE_MODEL=hy4-flash、AI_MAX_TOKENS=4096、WORKER_MAX_ATTEMPTS=2、AI_IMAGE_ENABLED=false
4. 密钥一律走云托管环境变量，.env 不进镜像（.dockerignore 已排除）
