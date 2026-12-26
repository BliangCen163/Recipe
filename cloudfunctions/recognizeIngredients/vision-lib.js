// 食材识别纯函数模块（CommonJS，零外部依赖，便于 node:test 直测）
// 由云函数 recognizeIngredients 调用；不包含任何网络/数据库逻辑。

const DAILY_LIMIT = 100
const MAX_IMAGE_BYTES = 2 * 1024 * 1024

function buildVisionPrompt() {
	return [
		'你是一个食材识别助手。识别图中所有食材，忽略非食材物体与背景。',
		'仅输出 JSON，形如 {"ingredients":[{"name":"西红柿","amount":"3个"}]}；amount 拿不准时留空字符串。',
		'名称优先使用国内常用名（如「西红柿」而非「番茄」），并尽量映射到常见食材词表：',
		'肉类蛋白（鸡蛋/牛肉/猪肉/鸡肉/虾仁/排骨）、蔬菜菌菇（土豆/西红柿/青椒/洋葱/白菜/胡萝卜/茄子/豆角）、',
		'主食碳水（面条/米饭/馒头/饺子皮/面粉）、调味基础（酱油/醋/豆瓣酱/蚝油/料酒）。',
		'图里没有食材时输出 {"ingredients":[]}。'
	].join('')
}

function parseVisionResponse(content) {
	if (typeof content !== 'string' || !content) {
		return null
	}

	const text = content.replace(/```(?:json)?/gi, '').trim()
	const start = text.indexOf('{')
	const end = text.lastIndexOf('}')
	if (start === -1 || end === -1 || end <= start) {
		return null
	}

	try {
		const parsed = JSON.parse(text.slice(start, end + 1))
		if (parsed && Array.isArray(parsed.ingredients)) {
			return { ingredients: parsed.ingredients }
		}
		return null
	} catch (e) {
		return null
	}
}

function isAllowedPhotoFileId(fileID) {
	return typeof fileID === 'string' && fileID.length > 0 && fileID.includes('/ingredients-photos/')
}

function isImageBufferValid(buffer, maxBytes) {
	const limit = typeof maxBytes === 'number' ? maxBytes : MAX_IMAGE_BYTES
	return !!buffer && Buffer.isBuffer(buffer) && buffer.length > 0 && buffer.length <= limit
}

function detectImageMime(buffer) {
	if (!buffer || !Buffer.isBuffer(buffer) || buffer.length < 4) {
		return 'image/jpeg'
	}
	if (buffer[0] === 0xff && buffer[1] === 0xd8) {
		return 'image/jpeg'
	}
	if (buffer[0] === 0x89 && buffer[1] === 0x50 && buffer[2] === 0x4e && buffer[3] === 0x47) {
		return 'image/png'
	}
	if (buffer[0] === 0x52 && buffer[1] === 0x49 && buffer[2] === 0x46 && buffer[3] === 0x46) {
		return 'image/webp'
	}
	return 'image/jpeg'
}

function isWithinDailyLimit(stats, dateKey, limit) {
	const cap = typeof limit === 'number' ? limit : DAILY_LIMIT
	const visionDaily = stats && stats.visionDaily
	if (!visionDaily || visionDaily.date !== dateKey) {
		return true
	}
	return (typeof visionDaily.count === 'number' ? visionDaily.count : 0) < cap
}

module.exports = {
	DAILY_LIMIT,
	MAX_IMAGE_BYTES,
	buildVisionPrompt,
	parseVisionResponse,
	isAllowedPhotoFileId,
	isImageBufferValid,
	detectImageMime,
	isWithinDailyLimit
}
