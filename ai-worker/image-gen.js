// AI 菜品配图模块（CommonJS，纯函数与编排分离；无副作用，可被 node:test 直测）
// 生图走 CloudBase AI 图片生成模型 hy-image-v3.5-preview（cloudbase 路由），
// 生成的图片 URL 12 小时失效，必须立即下载并转存云存储。
const https = require('https')

const DEFAULT_IMAGE_SIZE = '1024x1024'
const DEFAULT_MAX_MEAL_PLAN_IMAGES = 3
const IMAGE_MODEL = 'hy-image-v3.5-preview'
const STYLE_SUFFIX = '，专业美食摄影，俯拍45度，自然光，白瓷盘盛放，背景干净，真实感'

function buildImagePrompt(recipe) {
	const title = (recipe && recipe.title) || '家常菜'
	const ingredients = Array.isArray(recipe && recipe.ingredients) ? recipe.ingredients : []
	const names = ingredients
		.map((item) => (item && item.name ? String(item.name).trim() : ''))
		.filter(Boolean)
		.slice(0, 4)

	const mainPart = names.length ? `，主料：${names.join('、')}` : ''
	return `${title}${mainPart}${STYLE_SUFFIX}`
}

function readImageConfig(env) {
	const e = env || process.env
	const enabledRaw = String(e.AI_IMAGE_ENABLED === undefined ? 'false' : e.AI_IMAGE_ENABLED).trim().toLowerCase()
	return {
		enabled: enabledRaw !== 'false' && enabledRaw !== '0',
		size: String(e.AI_IMAGE_SIZE || DEFAULT_IMAGE_SIZE).trim() || DEFAULT_IMAGE_SIZE,
		maxMealPlanImages: Number(e.AI_IMAGE_MAX_MEAL_PLAN) || DEFAULT_MAX_MEAL_PLAN_IMAGES
	}
}

async function generateDishImage(app, prompt, size) {
	const imageModel = app.ai().createImageModel('cloudbase')
	const res = await imageModel.generateImage({
		model: IMAGE_MODEL,
		size: size || DEFAULT_IMAGE_SIZE,
		messages: [{ role: 'user', content: [{ type: 'text', text: prompt }] }]
	})

	const image = res && res.choices && res.choices[0] && res.choices[0].delta && res.choices[0].delta.image
	if (!image || !image.url) {
		throw new Error('生图未返回图片')
	}

	return image
}

function downloadImage(url) {
	return new Promise((resolve, reject) => {
		https.get(url, (response) => {
			if (response.statusCode !== 200) {
				reject(new Error(`生图下载失败（${response.statusCode}）`))
				response.resume()
				return
			}
			const chunks = []
			response.on('data', (chunk) => chunks.push(chunk))
			response.on('end', () => resolve(Buffer.concat(chunks)))
			response.on('error', reject)
		}).on('error', reject)
	})
}

async function saveImageToStorage(app, url, cloudPath) {
	const buffer = await downloadImage(url)
	const res = await app.uploadFile({ cloudPath, fileContent: buffer })
	return res.fileID
}

module.exports = {
	IMAGE_MODEL,
	DEFAULT_IMAGE_SIZE,
	DEFAULT_MAX_MEAL_PLAN_IMAGES,
	buildImagePrompt,
	readImageConfig,
	generateDishImage,
	downloadImage,
	saveImageToStorage
}
