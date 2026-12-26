// 前端拍照识别工具（ESM，与项目 utils 其他文件一致；HBuilderX/Vite 不识别源码里的 CommonJS 具名导出）
// wx/uni 为小程序运行时全局，仅在函数体内使用；纯函数可被 node:test 直测
export function buildPhotoCloudPath(openid, ts) {
	return `ingredients-photos/${openid || 'anon'}-${ts}.jpg`
}

export function mergeVisionIngredients(customList, visionList) {
	const result = []
	const seen = new Set()

	const pushItem = (raw) => {
		const name = String(raw == null ? '' : raw).trim()
		if (!name || seen.has(name)) {
			return
		}
		seen.add(name)
		result.push(name)
	}

	;(Array.isArray(customList) ? customList : []).forEach(pushItem)
	;(Array.isArray(visionList) ? visionList : []).forEach((item) => {
		pushItem(item && typeof item === 'object' ? item.name : item)
	})

	return result
}

export function recognizeIngredientsFromPhoto() {
	return new Promise((resolve) => {
		uni.chooseMedia({
			count: 1,
			mediaType: ['image'],
			sizeType: ['compressed'],
			sourceType: ['album', 'camera'],
			success: async (chooseRes) => {
				try {
					const tempFile = chooseRes && chooseRes.tempFiles && chooseRes.tempFiles[0]
					let filePath = tempFile && tempFile.tempFilePath
					if (!filePath) {
						resolve({ success: false, errorMessage: '没有拿到图片，请重试' })
						return
					}

					// 超过 1MB 再压缩一次（sizeType compressed 已压过一次，此处兜底）
					const fileSize = tempFile.size || 0
					if (fileSize > 1 * 1024 * 1024) {
						const compressed = await new Promise((res2, rej2) => {
							uni.compressImage({ src: filePath, quality: 60, success: res2, fail: rej2 })
						})
						filePath = (compressed && compressed.tempFilePath) || filePath
					}

					const openid = uni.getStorageSync('openid') || ''
					const uploaded = await new Promise((res2, rej2) => {
						wx.cloud.uploadFile({
							cloudPath: buildPhotoCloudPath(openid, Date.now()),
							filePath,
							success: res2,
							fail: rej2
						})
					})
					const fileID = uploaded && uploaded.fileID

					const callResult = await wx.cloud.callFunction({
						name: 'recognizeIngredients',
						data: { fileID }
					})
					const result = callResult && callResult.result

					if (result && result.success) {
						const ingredients = (result.data && result.data.ingredients) || []
						resolve({ success: true, ingredients })
					} else {
						resolve({
							success: false,
							errorMessage: (result && result.errorMessage) || '识别失败，请重试'
						})
					}
				} catch (e) {
					resolve({
						success: false,
						errorMessage: (e && e.message) || '识别失败，请重试'
					})
				}
			},
			fail: (err) => {
				resolve({
					success: false,
					errorMessage: (err && err.errMsg && err.errMsg.includes('cancel'))
						? '已取消'
						: '无法访问相册或相机'
				})
			}
		})
	})
}
