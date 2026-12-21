import assert from 'node:assert/strict'
import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import {
  EXPECTED_SKILL_NAMES,
  buildOverlayPatch,
  validateModelConfig,
  validateSkillAssets,
} from '../entrypoint.mjs'

function validModel(overrides = {}) {
  return {
    base_url: 'https://gateway.example/v1',
    model: 'assessment-model',
    context_window: 131072,
    max_tokens: 8192,
    compat: {},
    ...overrides,
  }
}

test('model configuration accepts empty and non-empty compatibility objects', () => {
  assert.deepEqual(validateModelConfig(validModel()), validModel())
  const compatible = validModel({ compat: { maxTokensField: 'max_tokens' } })
  assert.deepEqual(validateModelConfig(compatible), compatible)
})

test('model configuration rejects unsafe URLs, limits, keys, and compatibility values', () => {
  const invalid = [
    [{ base_url: 'file:///tmp/gateway' }, /http or https/u],
    [{ base_url: ' https://gateway.example/v1 ' }, /surrounding whitespace/u],
    [{ base_url: 'https://user:pass@gateway.example/v1' }, /credentials/u],
    [{ base_url: 'https://gateway.example/v1?mode=test' }, /query string or fragment/u],
    [{ base_url: 'https://gateway.example/v1#part' }, /query string or fragment/u],
    [{ base_url: 'https://gateway.example/v1/chat/completions/' }, /API root/u],
    [{ model: '   ' }, /non-empty string/u],
    [{ context_window: 0 }, /context_window/u],
    [{ max_tokens: 0 }, /max_tokens/u],
    [{ max_tokens: 131072 }, /smaller than context_window/u],
    [{ compat: [] }, /compat must be a JSON object/u],
    [{ compat: null }, /compat must be a JSON object/u],
  ]
  for (const [override, expected] of invalid) {
    assert.throws(() => validateModelConfig(validModel(override)), expected)
  }
  assert.throws(() => validateModelConfig({ ...validModel(), extra: true }), /unsupported field/u)
  const { compat: _compat, ...missing } = validModel()
  assert.throws(() => validateModelConfig(missing), /missing required field "compat"/u)
})

test('generated overlay pins the provider, sandbox modes, and complete tool schemas without credentials', () => {
  const secret = 'must-not-appear-in-generated-config'
  const patch = buildOverlayPatch({
    model: validateModelConfig(validModel()),
    prompt: 'Deployment prompt.',
    workspace: '/workspace/results',
    skillsAssetDir: '/repo/packages/cryptanalysis/skill-cryptanalysis/assets',
  })

  const byId = new Map(patch.map(row => [row.id, row]))
  assert.equal(byId.get('plugin-manager'), undefined)
  assert.equal(byId.get('tool-plugin-manager'), undefined)
  assert.equal(byId.get('plugin-package-inventory-deepseek')?.disabled, true)
  assert.equal(byId.get('system-prompt')?.disabled, undefined)
  assert.deepEqual(byId.get('agent-default-model')?.config, {
    provider: 'pqagent-model',
    model: 'assessment-model',
  })

  const provider = byId.get('llm-pi-ai')?.config.providers['pqagent-model']
  assert.equal(provider.api, 'openai-completions')
  assert.equal(provider.apiKeyEnv, 'PQAGENT_API_KEY')
  assert.deepEqual(provider.models, [{
    id: 'assessment-model',
    contextWindow: 131072,
    maxTokens: 8192,
    reasoningEfforts: false,
  }])
  assert.deepEqual(provider.retryPolicy, { mode: 'normal', maxRetries: 1 })

  assert.deepEqual(byId.get('system-prompt')?.config, {
    includeHarnessIdentity: false,
    personaPrefix: 'Deployment prompt.',
  })
  assert.equal(byId.get('workspace-controller')?.config.documentsDirectory, '/workspace/results')
  assert.deepEqual(byId.get('agent-preset-registry')?.config, {
    default: 'standard',
    selectedDefault: 'standard',
  })
  assert.equal(
    byId.get('skill-cryptanalysis')?.config.assetRoot,
    '/repo/packages/cryptanalysis/skill-cryptanalysis/assets',
  )

  const tools = byId.get('tool-cryptanalysis-local')?.config.tools
  assert.equal(tools.length, 2)
  for (const tool of tools) {
    assert.equal(tool.permissionMode, 'workspace-write')
    assert.equal(tool.workingDirectory, '/workspace/results')
    assert.deepEqual(tool.envAllowlist, [])
  }
  assert.deepEqual(tools[0].parameters, [])
  assert.equal(tools[0].timeoutMs, 120000)
  assert.equal(tools[0].maxOutputBytes, 262144)
  assert.deepEqual(tools[1].parameters.map(parameter => parameter.name), [
    'pdf',
    'output',
    'ocr',
    'language',
    'maxPages',
  ])
  assert.equal(tools[1].timeoutMs, 300000)
  assert.equal(tools[1].maxOutputBytes, 65536)
  assert.equal(JSON.stringify(patch).includes(secret), false)
})

test('skill asset validation requires exactly the expected directories and SKILL.md files', async () => {
  const root = await mkdtemp(join(tmpdir(), 'pqagent-skills-'))
  try {
    for (const name of EXPECTED_SKILL_NAMES) {
      const directory = join(root, name)
      await mkdir(directory)
      await writeFile(join(directory, 'SKILL.md'), `# ${name}\n`)
    }
    assert.deepEqual(await validateSkillAssets(root), [...EXPECTED_SKILL_NAMES].sort())

    await rm(join(root, EXPECTED_SKILL_NAMES[0], 'SKILL.md'))
    await assert.rejects(
      validateSkillAssets(root),
      /SKILL\.md does not exist/u,
    )
    await writeFile(join(root, EXPECTED_SKILL_NAMES[0], 'SKILL.md'), '# restored\n')
    await mkdir(join(root, 'unexpected-skill'))
    await writeFile(join(root, 'unexpected-skill', 'SKILL.md'), '# unexpected\n')
    await assert.rejects(
      validateSkillAssets(root),
      /exactly 12 skill directories, found 13/u,
    )
  } finally {
    await rm(root, { recursive: true, force: true })
  }
})
