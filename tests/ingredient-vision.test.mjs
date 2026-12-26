// Unit tests for utils/ingredient-vision.js (node:test, ESM)
import test from 'node:test'
import assert from 'node:assert/strict'
import { mergeVisionIngredients, buildPhotoCloudPath, recognizeIngredientsFromPhoto } from '../utils/ingredient-vision.js'

test('mergeVisionIngredients: 自定义在前、识别结果追加', () => {
  assert.deepEqual(
    mergeVisionIngredients(['鸡蛋'], [{ name: '西红柿', amount: '3个' }]),
    ['鸡蛋', '西红柿']
  )
})

test('mergeVisionIngredients: 与已有食材重复时去重', () => {
  assert.deepEqual(
    mergeVisionIngredients(['西红柿'], [{ name: '西红柿', amount: '' }]),
    ['西红柿']
  )
})

test('mergeVisionIngredients: 识别结果名称去空白', () => {
  assert.deepEqual(mergeVisionIngredients([], [{ name: ' 土豆 ' }]), ['土豆'])
})

test('mergeVisionIngredients: 空识别结果原样返回', () => {
  assert.deepEqual(mergeVisionIngredients(['鸡蛋'], []), ['鸡蛋'])
})

test('mergeVisionIngredients: 识别结果内部重复只保留一次', () => {
  assert.deepEqual(
    mergeVisionIngredients(['鸡蛋'], [{ name: '青椒' }, { name: '青椒' }]),
    ['鸡蛋', '青椒']
  )
})

test('mergeVisionIngredients: excluded 排除已勾选食材（仅作用于识别结果）', () => {
  assert.deepEqual(
    mergeVisionIngredients(['鸡蛋'], [{ name: '西红柿' }, { name: '鸡蛋' }], ['鸡蛋']),
    ['鸡蛋', '西红柿']
  )
  assert.deepEqual(
    mergeVisionIngredients(['土豆'], [{ name: '鸡蛋' }, { name: '青椒' }], ['鸡蛋']),
    ['土豆', '青椒']
  )
  assert.deepEqual(
    mergeVisionIngredients([], [{ name: '青椒' }], ['西红柿']),
    ['青椒']
  )
})

test('buildPhotoCloudPath: 常规与匿名路径', () => {
  assert.equal(buildPhotoCloudPath('abc', 1700000000000), 'ingredients-photos/abc-1700000000000.jpg')
  assert.equal(buildPhotoCloudPath('', 1), 'ingredients-photos/anon-1.jpg')
})

test('recognizeIngredientsFromPhoto: 导出为函数', () => {
  assert.equal(typeof recognizeIngredientsFromPhoto, 'function')
})
