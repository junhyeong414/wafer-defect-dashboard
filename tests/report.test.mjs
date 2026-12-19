import test from 'node:test'
import assert from 'node:assert/strict'
import { csvCell, markdown } from '../src/report.ts'

test('CSV separates untested and zero, quotes identifiers and treats formula-like IDs as text', () => {
  assert.equal(csvCell(null), '""')
  assert.equal(csvCell(0), '"0"')
  assert.equal(csvCell('001,"A",2'), '"001,""A"",2"')
  assert.equal(csvCell(' =1'), "\"' =1\"")
})

test('export preserves evidence, unverified status and escapes untrusted identifiers', () => {
  const md = markdown({source:'<html>\n# header', summary:['D'], findings:['[1] D'], hypotheses:['가설'],
    limits:'확인 불가', checks:['재검사'], evidence:[{reference:1, scope:'D', tool:'rank', lines:['수율 0.0%']}]})
  for (const s of ['Investigation Summary','Key Findings','Evidence','Hypotheses','Engineering Checks','확인 불가','수율 0.0%'])
    assert.ok(md.includes(s))
  assert.ok(!md.includes('<html>') && !md.includes('\n# header'))
})
