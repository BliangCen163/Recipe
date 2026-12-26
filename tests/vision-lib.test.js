// Unit tests for cloudfunctions/recognizeIngredients/vision-lib.js (node:test, CommonJS)
const test = require('node:test')
const assert = require('node:assert/strict')
const lib = require('../cloudfunctions/recognizeIngredients/vision-lib.js')

test('parseVisionResponse: 剥 ```json 围栏取 JSON', () => {
  const r = lib.parseVisionResponse('```json\n{"ingredients":[{"name":"西红柿","amount":"3个"}]}\n```')
  assert.deepEqual(r, { ingredients: [{ name: '西红柿', amount: '3个' }] })
})

test('parseVisionResponse: 前后杂文时截取 JSON 区间', () => {
  const r = lib.parseVisionResponse('前面杂文 {"ingredients":[]} 后面杂文')
  assert.deepEqual(r, { ingredients: [] })
})

test('parseVisionResponse: 空结果合法 JSON 返回空数组', () => {
  assert.deepEqual(lib.parseVisionResponse('{"ingredients":[]}'), { ingredients: [] })
})

test('parseVisionResponse: 无法解析返回 null', () => {
  assert.equal(lib.parseVisionResponse('完全不合法'), null)
  assert.equal(lib.parseVisionResponse(''), null)
  assert.equal(lib.parseVisionResponse('{"steps":[]}'), null)
})

test('isAllowedPhotoFileId: 允许 ingredients-photos 前缀', () => {
  assert.equal(lib.isAllowedPhotoFileId('cloud://env.xx/ingredients-photos/u-1.jpg'), true)
})

test('isAllowedPhotoFileId: 拒绝其他前缀与非法类型', () => {
  assert.equal(lib.isAllowedPhotoFileId('cloud://env.xx/avatars/u-1.jpg'), false)
  assert.equal(lib.isAllowedPhotoFileId(123), false)
  assert.equal(lib.isAllowedPhotoFileId(''), false)
  assert.equal(lib.isAllowedPhotoFileId(null), false)
})

test('isImageBufferValid: 大小与类型边界', () => {
  assert.equal(lib.isImageBufferValid(Buffer.alloc(1024)), true)
  assert.equal(lib.isImageBufferValid(Buffer.alloc(2 * 1024 * 1024 + 1)), false)
  assert.equal(lib.isImageBufferValid(null), false)
})

test('isWithinDailyLimit: 无记录/跨日/未达上限/达上限', () => {
  assert.equal(lib.isWithinDailyLimit(undefined, '2026-12-26'), true)
  assert.equal(lib.isWithinDailyLimit({ visionDaily: { date: '2026-12-25', count: 999 } }, '2026-12-26'), true)
  assert.equal(lib.isWithinDailyLimit({ visionDaily: { date: '2026-12-26', count: 99 } }, '2026-12-26'), true)
  assert.equal(lib.isWithinDailyLimit({ visionDaily: { date: '2026-12-26', count: 100 } }, '2026-12-26'), false)
  assert.equal(lib.isWithinDailyLimit({ visionDaily: { date: '2026-12-26', count: 101 } }, '2026-12-26'), false)
})

test('buildVisionPrompt: 返回含关键要求的字符串', () => {
  const p = lib.buildVisionPrompt()
  assert.equal(typeof p, 'string')
  assert.ok(p.length > 0)
  assert.ok(p.includes('ingredients'))
  assert.ok(p.includes('JSON'))
  assert.ok(p.includes('{"ingredients":[]}'))
})

test('detectImageMime: 按魔数识别 jpeg/png/webp', () => {
  assert.equal(lib.detectImageMime(Buffer.from([0xff, 0xd8, 0xff, 0xe0])), 'image/jpeg')
  assert.equal(lib.detectImageMime(Buffer.from([0x89, 0x50, 0x4e, 0x47])), 'image/png')
  assert.equal(lib.detectImageMime(Buffer.from([0x52, 0x49, 0x46, 0x46])), 'image/webp')
  assert.equal(lib.detectImageMime(Buffer.from([0x00, 0x01, 0x02, 0x03])), 'image/jpeg')
  assert.equal(lib.detectImageMime(null), 'image/jpeg')
})
