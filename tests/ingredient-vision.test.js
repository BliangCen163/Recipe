// Unit tests for utils/ingredient-vision.js (node:test, CommonJS)
const test = require('node:test')
const assert = require('node:assert/strict')
const lib = require('../utils/ingredient-vision.js')

test('mergeVisionIngredients: 自定义在前、识别结果追加', () => {
  assert.deepEqual(
    lib.mergeVisionIngredients(['鸡蛋'], [{ name: '西红柿', amount: '3个' }]),
    ['鸡蛋', '西红柿']
  )
})

test('mergeVisionIngredients: 与已有食材重复时去重', () => {
  assert.deepEqual(
    lib.mergeVisionIngredients(['西红柿'], [{ name: '西红柿', amount: '' }]),
    ['西红柿']
  )
})

test('mergeVisionIngredients: 识别结果名称去空白', () => {
  assert.deepEqual(lib.mergeVisionIngredients([], [{ name: ' 土豆 ' }]), ['土豆'])
})

test('mergeVisionIngredients: 空识别结果原样返回', () => {
  assert.deepEqual(lib.mergeVisionIngredients(['鸡蛋'], []), ['鸡蛋'])
})

test('mergeVisionIngredients: 识别结果内部重复只保留一次', () => {
  assert.deepEqual(
    lib.mergeVisionIngredients(['鸡蛋'], [{ name: '青椒' }, { name: '青椒' }]),
    ['鸡蛋', '青椒']
  )
})

test('buildPhotoCloudPath: 常规与匿名路径', () => {
  assert.equal(lib.buildPhotoCloudPath('abc', 1700000000000), 'ingredients-photos/abc-1700000000000.jpg')
  assert.equal(lib.buildPhotoCloudPath('', 1), 'ingredients-photos/anon-1.jpg')
})
