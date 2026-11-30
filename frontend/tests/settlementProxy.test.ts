import {test} from 'node:test';
import assert from 'node:assert/strict';
import {settlementProxy} from '../src/settlementProxy.ts';
const city = (id: string, population: number, iso = 'CN', province: string | null = 'Hubei'): any => ({
  type: 'Feature', id, geometry: {type: 'Point', coordinates: [114.3, 30.6]},
  properties: {name: id, iso2: iso, province, population_weight: population},
});
test('visual estimate uses original locations and conserves each reported regional total', () => {
  const input = [city('a', 300), city('b', 100), city('c', 100, 'DE')];
  const result = settlementProxy(input, new Map([['CN', {value: 80}], ['DE', {value: 10}]]), false);
  assert.deepEqual(result.map(f => f.properties.estimated_weight), [60, 20, 10]);
  assert.deepEqual(result.map(f => f.geometry), input.map(f => f.geometry));
  assert.equal(result[0].properties.regional_report_value, 80);
  assert.match(result[0].properties.location_method, /NOT reported city cases/);
  assert.equal('estimated_weight' in input[0].properties, false);
});
test('missing, zero, revised negative and invalid values never create red points', () => {
  for (const value of [null, 0, -10, NaN, Infinity, '123']) {
    assert.deepEqual(settlementProxy([city('a', 100)], new Map([['CN', {value}]]), false), []);
  }
  assert.deepEqual(settlementProxy([city('a', 0)], new Map([['CN', {value: 10}]]), false), []);
  assert.deepEqual(settlementProxy([city('a', 100)], new Map(), false), []);
});
test('province mode never distributes the national total or unmatched settlements', () => {
  const result = settlementProxy([city('a', 100), city('b', 100, 'CN', null), city('c', 100, 'CN', 'Tibet')],
    new Map([['Hubei', {value: 20}], ['CN', {value: 50000}]]), true);
  assert.equal(result.length, 1);
  assert.equal(result[0].properties.estimated_weight, 20);
  assert.equal(result[0].properties.report_scope, 'province');
});
