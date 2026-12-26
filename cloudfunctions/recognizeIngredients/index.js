// 云函数：拍食材识别
// 入参 { fileID } → 下载云存储图片 → 转 base64 → 调 CloudBase AI 网关视觉模型 → 解析食材 JSON
// 返回 { success:true, data:{ ingredients:[{name,amount}] } } 或 { success:false, errorMessage }
const cloud = require('wx-server-sdk')
const https = require('https')
const {
	buildVisionPrompt,
	parseVisionResponse,
	isAllowedPhotoFileId,
	isImageBufferValid,
	detectImageMime,
	isWithinDailyLimit
} = require('./vision-lib')

cloud.init({ env: cloud.DYNAMIC_CURRENT_ENV })

const DEFAULT_PROVIDER = 'cloudbase'
const DEFAULT_MODEL = 'hy4-flash'
const DAILY_LIMIT = 100

function httpPostJson(url, headers, body) {
	return new Promise((resolve, reject) => {
		const request = https.request(
			url,
			{ method: 'POST', headers, timeout: 12000 },
			(response) => {
				let raw = ''
				response.setEncoding('utf8')
				response.on('data', (chunk) => { raw += chunk })
				response.on('end', () => {
					if (response.statusCode >= 200 && response.statusCode < 300) {
						try { resolve(JSON.parse(raw)) } catch (e) { reject(new Error('AI 响应不是合法 JSON')) }
						return
					}
					reject(new Error(`AI 接口请求失败（${response.statusCode}）`))
				})
			}
		)
		request.on('timeout', () => {
			request.destroy(new Error('AI 接口超时'))
		})
		request.on('error', reject)
		request.write(JSON.stringify(body))
		request.end()
	})
}

// 北京时间日期（云函数运行环境时区不保证，不能用 toISOString 直接取日期）
function beijingDateKey() {
	return new Date(Date.now() + 8 * 3600 * 1000).toISOString().slice(0, 10)
}

async function persistDailyLimit(db, openid, dateKey) {
	// 先读当前记录，决定是增量还是重置（跨日重置为 1）
	try {
		const res = await db.collection('users').doc(openid).get()
		const stats = (res && res.data && res.data.stats) || {}
		const visionDaily = stats.visionDaily || {}
		if (visionDaily.date === dateKey && typeof visionDaily.count === 'number') {
			await db.collection('users').doc(openid).update({
				data: { 'stats.visionDaily.count': db.command.inc(1) }
			})
			return
		}
		await db.collection('users').doc(openid).update({
			data: { 'stats.visionDaily': { date: dateKey, count: 1 } }
		})
	} catch (e) {
		// 用户文档缺失兜底（正常流程登录已建档）：创建最小文档
		try {
			await db.collection('users').add({
				data: {
					_id: openid,
					_openid: openid,
					openid,
					nickname: '美食爱好者',
					stats: { visionDaily: { date: dateKey, count: 1 } },
					schemaVersion: 2,
					createdAt: db.serverDate(),
					updatedAt: db.serverDate()
				}
			})
		} catch (err2) {
			console.error('[recognizeIngredients] 限额计数写入失败', err2)
		}
	}
}

exports.main = async (event) => {
	const { fileID } = event || {}

	if (!isAllowedPhotoFileId(fileID)) {
		return { success: false, errorMessage: 'fileID 不合法' }
	}

	const apiKey = process.env.CLOUDBASE_API_KEY || ''
	const envId = process.env.CLOUDBASE_ENV_ID || process.env.TCB_ENV || ''
	const provider = process.env.CLOUDBASE_VISION_PROVIDER || DEFAULT_PROVIDER
	const model = process.env.CLOUDBASE_VISION_MODEL || DEFAULT_MODEL
	const apiUrl = process.env.CLOUDBASE_VISION_API_URL || (
		envId
			? `https://${envId}.api.tcloudbasegateway.com/v1/ai/${provider}/v1/chat/completions`
			: ''
	)

	if (!apiKey || !apiUrl) {
		return { success: false, errorMessage: '服务未配置，请先手动选择' }
	}

	let fileContent
	try {
		const downloadResult = await cloud.downloadFile({ fileID })
		fileContent = downloadResult.fileContent
	} catch (e) {
		console.error('[recognizeIngredients] 下载失败', e)
		return { success: false, errorMessage: '图片下载失败，请重试' }
	}

	if (!isImageBufferValid(fileContent)) {
		return { success: false, errorMessage: '图片太大或格式不支持' }
	}

	const { OPENID } = cloud.getWXContext()
	if (!OPENID) {
		return { success: false, errorMessage: '未获取到用户身份，请稍后重试' }
	}

	const db = cloud.database()
	const dateKey = beijingDateKey()

	let userDoc = null
	try {
		const userResult = await db.collection('users').doc(OPENID).get()
		userDoc = userResult && userResult.data
	} catch (e) {
		userDoc = null
	}
	if (!isWithinDailyLimit(userDoc, dateKey, DAILY_LIMIT)) {
		return { success: false, errorMessage: '今天识别次数用完了，试试手动选择' }
	}

	const mime = detectImageMime(fileContent)
	const dataUrl = `data:${mime};base64,${fileContent.toString('base64')}`

	const payload = {
		model,
		temperature: 0.2,
		max_tokens: 300,
		thinking: { type: 'disabled' },
		messages: [
			{
				role: 'user',
				content: [
					{ type: 'text', text: buildVisionPrompt() },
					{ type: 'image_url', image_url: { url: dataUrl } }
				]
			}
		]
	}

	let content
	try {
		const result = await httpPostJson(
			apiUrl,
			{
				'Content-Type': 'application/json',
				Authorization: `Bearer ${apiKey}`
			},
			payload
		)
		content = (result && result.choices && result.choices[0] && result.choices[0].message && result.choices[0].message.content) || ''
	} catch (e) {
		console.error('[recognizeIngredients] 网关调用失败', e)
		const isTimeout = e && e.message && e.message.includes('超时')
		return { success: false, errorMessage: isTimeout ? '识别超时，请重试' : '识别服务异常，请重试' }
	}

	const parsed = parseVisionResponse(content)
	if (!parsed) {
		return { success: false, errorMessage: '识别结果解析失败，请重试' }
	}

	await persistDailyLimit(db, OPENID, dateKey)

	return { success: true, data: { ingredients: parsed.ingredients } }
}
