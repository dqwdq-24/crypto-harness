import assert from 'node:assert/strict'
import test from 'node:test'
import { extractLoginUrl } from '../verify.mjs'

const PUBLIC_URL = 'https://pqagent.cryptollm.net/'
const TOKEN = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQ'

test('login URL extraction selects only a tokenized URL on the configured public root', () => {
  const logs = [
    'starting',
    `\u001b[32mcrypto-harness web: ${PUBLIC_URL}?token=short\u001b[0m`,
    `crypto-harness web: ${PUBLIC_URL}?token=${TOKEN}&extra=ignored`,
    `crypto-harness web: https://untrusted.example/?token=${TOKEN}`,
    `crypto-harness web: ${PUBLIC_URL}?token=${TOKEN}`,
  ].join('\n')
  assert.equal(extractLoginUrl(logs, PUBLIC_URL).href, `${PUBLIC_URL}?token=${TOKEN}`)
})

test('login URL extraction rejects missing or ambiguous token parameters without echoing them', () => {
  assert.throws(
    () => extractLoginUrl('crypto-harness web: https://pqagent.cryptollm.net/', PUBLIC_URL),
    /no valid tokenized login URL/u,
  )
  assert.throws(
    () => extractLoginUrl(
      `crypto-harness web: ${PUBLIC_URL}?token=${TOKEN}&token=${TOKEN}`,
      PUBLIC_URL,
    ),
    /no valid tokenized login URL/u,
  )
})
