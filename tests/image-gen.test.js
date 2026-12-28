// Unit tests for ai-worker/image-gen.js (node:test, CommonJS)
const test = require('node:test')
const assert = require('node:assert/strict')
const img = require('../ai-worker/image-gen.js')

test('buildImagePrompt: 包含菜名与至多4种主料', () => {
  const p = img.buildImagePrompt({
    title: '番茄炒蛋',
    ingredients: [
      { name: '番茄', amount: '2个' },
      { name: '鸡蛋', amount: '3个' },
      { name: '葱', amount: '' },
      { name: '盐', amount: '' },
      { name: '油', amount: '' }
    ]
  })
  assert.ok(p.startsWith('番茄炒蛋'))
  assert.ok(p.includes('番茄'))
  assert.ok(p.includes('鸡蛋'))
  assert.ok(p.includes('葱'))
  assert.ok(p.includes('盐'))
  assert.ok(!p.includes('油'))
})

test('buildImagePrompt: 固定美食摄影风格词', () => {
  const p = img.buildImagePrompt({ title: '红烧肉', ingredients: [{ name: '五花肉' }] })
  assert.ok(p.includes('专业美食摄影'))
  assert.ok(p.includes('白瓷盘'))
})

test('buildImagePrompt: 无食材与空标题的兜底', () => {
  const p1 = img.buildImagePrompt({ title: '青椒土豆丝', ingredients: [] })
  assert.ok(p1.startsWith('青椒土豆丝'))
  assert.ok(p1.includes('专业美食摄影'))
  const p2 = img.buildImagePrompt({})
  assert.ok(p2.startsWith('家常菜'))
})

test('readImageConfig: 默认关闭与覆盖', () => {
  const d = img.readImageConfig({})
  assert.equal(d.enabled, false)
  assert.equal(d.size, '1024x1024')
  assert.equal(d.maxMealPlanImages, 3)
  const on = img.readImageConfig({ AI_IMAGE_ENABLED: 'true', AI_IMAGE_SIZE: '768x768', AI_IMAGE_MAX_MEAL_PLAN: '2' })
  assert.equal(on.enabled, true)
  assert.equal(on.size, '768x768')
  assert.equal(on.maxMealPlanImages, 2)
})
