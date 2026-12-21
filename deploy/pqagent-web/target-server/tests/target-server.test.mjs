import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { execFile } from 'node:child_process'
import {
  chmod,
  lstat,
  mkdir,
  mkdtemp,
  readFile,
  readlink,
  readdir,
  rm,
  writeFile,
} from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { promisify } from 'node:util'
import { after, test } from 'node:test'
import { EXPECTED_SKILL_NAMES } from '../../entrypoint.mjs'
import { isExcludedRuntimePath } from '../package-runtime.mjs'

const execFileAsync = promisify(execFile)
const HERE = dirname(fileURLToPath(import.meta.url))
const TARGET_SERVER = resolve(HERE, '..')
const PACKAGE_RUNTIME = join(TARGET_SERVER, 'package-runtime.mjs')
const EXPORT_BUNDLE = join(TARGET_SERVER, 'export-bundle.sh')
const IMPORT_BUNDLE = join(TARGET_SERVER, 'import-bundle.sh')
const IMAGE_ID = `sha256:${'1'.repeat(64)}`
const MANIFEST_ID = `sha256:${'2'.repeat(64)}`
const temporaryRoots = []

after(async () => {
  await Promise.all(temporaryRoots.map(root => rm(root, { recursive: true, force: true })))
})

async function temporaryDirectory(prefix) {
  const root = await mkdtemp(join(tmpdir(), prefix))
  temporaryRoots.push(root)
  return root
}

async function write(path, contents, mode = 0o644) {
  await mkdir(dirname(path), { recursive: true })
  await writeFile(path, contents)
  await chmod(path, mode)
}

async function executable(path, contents) {
  await write(path, contents, 0o755)
}

async function run(command, args, options = {}) {
  return execFileAsync(command, args, {
    encoding: 'utf8',
    maxBuffer: 16 * 1024 * 1024,
    ...options,
  })
}

async function createFixture() {
  const root = await temporaryDirectory('pqagent-target-test-')
  const repo = join(root, 'repo')
  const data = join(root, 'data')
  const nodeBin = join(root, 'node24')
  const landlock = join(root, 'landlock-run')
  await executable(nodeBin, `#!/bin/sh
if [ "\${1:-}" = --version ]; then printf 'v24.22.3\\n'; exit 0; fi
exec '${process.execPath}' "$@"
`)
  await executable(landlock, '#!/bin/sh\nexit 0\n')

  await write(join(repo, 'package.json'), '{"name":"fixture","private":true}\n')
  await write(join(repo, 'apps/cli/package.json'), JSON.stringify({
    name: 'fixture-cli',
    dependencies: {
      '@deepseek-ai/dsh-example': 'workspace:*',
      zod: '1.0.0',
    },
    devDependencies: {
      unused: '1.0.0',
    },
  }))
  await executable(join(repo, 'apps/cli/lib/bin.js'), '#!/usr/bin/env node\n')
  await write(join(repo, 'apps/cli/lib/bin.js.map'), '{}\n')
  await write(join(repo, 'apps/cli/src/not-runtime.ts'), 'export {}\n')
  await write(join(repo, 'apps/cli/scripts/build.js'), 'throw new Error("build only")\n')
  await write(join(repo, 'apps/cli/tests/not-runtime.js'), 'throw new Error()\n')
  await write(join(repo, 'apps/cli/README.md'), '# excluded\n')
  await write(join(repo, 'apps/cli/config/profile.yml'), 'profile: web\n')
  await write(join(repo, 'apps/web/package.json'), '{"name":"fixture-web"}\n')
  await write(join(repo, 'packages/bundle/web-app/package.json'), '{"name":"fixture-bundle"}\n')
  await write(join(repo, 'packages/bundle/web-app/cordis.patch.yml'), 'rows: []\n')
  await write(join(repo, 'packages/cryptanalysis/bundle-cryptanalysis/package.json'), '{"name":"fixture-patch"}\n')
  await write(join(repo, 'packages/cryptanalysis/bundle-cryptanalysis/pqagent.patch.yml'), 'rows: []\n')
  await write(join(repo, 'packages/cryptanalysis/bundle-cryptanalysis/tests/bad.spec.js'), 'bad\n')
  await write(join(repo, 'packages/cryptanalysis/skill-cryptanalysis/package.json'), '{"name":"fixture-skills"}\n')
  for (const skill of EXPECTED_SKILL_NAMES) {
    await write(join(repo, 'packages/cryptanalysis/skill-cryptanalysis/assets', skill, 'SKILL.md'), `# ${skill}\n`)
    await write(join(repo, 'packages/cryptanalysis/skill-cryptanalysis/assets', skill, 'tests/ignored.txt'), 'ignored\n')
  }
  await write(join(repo, 'packages/cryptanalysis/skill-cryptanalysis/assets', EXPECTED_SKILL_NAMES[0], 'examples/demo.ts'), 'example\n')

  const workspaceDependency = join(repo, 'packages/core/example')
  await write(join(workspaceDependency, 'package.json'), '{"name":"fixture-example"}\n')
  await write(join(workspaceDependency, 'lib/index.js'), 'export const ok = true\n')
  await write(join(workspaceDependency, 'lib/index.js.map'), '{}\n')
  await write(join(workspaceDependency, 'src/index.ts'), 'export {}\n')
  await write(join(workspaceDependency, 'tests/index.test.js'), 'bad\n')

  const externalDependency = join(repo, 'node_modules/.pnpm/zod@1.0.0/node_modules/zod')
  await write(join(externalDependency, 'package.json'), '{"name":"zod","version":"1.0.0"}\n')
  await write(join(externalDependency, 'index.js'), 'export {}\n')
  await write(join(repo, 'node_modules/.pnpm/unused@1.0.0/node_modules/unused/package.json'), '{"name":"unused"}\n')
  await mkdir(join(repo, 'apps/cli/node_modules/@deepseek-ai'), { recursive: true })
  await import('node:fs/promises').then(fs => fs.symlink(
    '../../../../packages/core/example',
    join(repo, 'apps/cli/node_modules/@deepseek-ai/dsh-example'),
  ))
  await import('node:fs/promises').then(fs => fs.symlink(
    '../../../node_modules/.pnpm/zod@1.0.0/node_modules/zod',
    join(repo, 'apps/cli/node_modules/zod'),
  ))
  await import('node:fs/promises').then(fs => fs.symlink(
    '../../../node_modules/.pnpm/unused@1.0.0/node_modules/unused',
    join(repo, 'apps/cli/node_modules/unused'),
  ))

  await write(join(repo, 'deploy/pqagent-web/entrypoint.mjs'), '// fixture\n')
  await write(join(repo, 'deploy/pqagent-web/verify.mjs'), '// fixture\n')
  await write(join(repo, 'deploy/pqagent-web/prompt.txt'), 'fixture prompt\n')
  await write(join(repo, 'deploy/pqagent-web/README.md'), '# not runtime\n')
  await write(join(repo, 'deploy/pqagent-web/tests/ignored.mjs'), 'ignored\n')
  await executable(join(repo, 'deploy/pqagent-web/run.sh'), '#!/bin/sh\nexit 0\n')
  await executable(join(repo, 'deploy/pqagent-web/target-server/start.sh'), '#!/bin/sh\nexit 0\n')
  await write(join(repo, 'deploy/pqagent-web/target-server/chat.cryptollm.net.conf'), '# fixture\n')
  await write(join(repo, 'deploy/pqagent-web/target-server/tests/ignored.mjs'), 'ignored\n')

  const config = join(data, 'config')
  const state = join(data, 'state')
  const workspace = join(data, 'workspace')
  await write(join(config, 'model.json'), '{"fixture":true}\n')
  await write(join(config, 'api-key'), 'SECRET-MUST-NOT-APPEAR\n', 0o600)
  await write(join(state, 'session.json'), '{}\n')
  await write(join(state, 'login-url.txt'), 'stale credential\n')
  await write(join(workspace, 'input/input.txt'), 'input\n')
  await write(join(workspace, 'results/result.txt'), 'result\n')
  await write(join(workspace, 'results/login-url.txt'), 'stale credential\n')
  return { root, repo, data, nodeBin, landlock, config, state, workspace }
}

async function packageFixture(fixture, output) {
  return run(process.execPath, [
    PACKAGE_RUNTIME,
    '--repo', fixture.repo,
    '--output', output,
    '--node-bin', fixture.nodeBin,
    '--landlock-bin', fixture.landlock,
    '--skip-validation',
  ])
}

async function createBundle(fixture, output) {
  const delivery = join(fixture.root, 'delivery')
  const image = join(delivery, 'image.tar.gz')
  await write(image, 'small image fixture\n')
  const digest = createHash('sha256').update('small image fixture\n').digest('hex')
  await write(join(delivery, 'IMAGE_SHA256SUMS'), `${digest}  image.tar.gz\n`)
  return run(EXPORT_BUNDLE, [
    '--output', output,
    '--repo', fixture.repo,
    '--image-archive', image,
    '--image', 'fixture-image:web',
    '--image-id', IMAGE_ID,
    '--manifest-id', MANIFEST_ID,
    '--config', fixture.config,
    '--state', fixture.state,
    '--workspace', fixture.workspace,
    '--node-bin', fixture.nodeBin,
    '--landlock-bin', fixture.landlock,
    '--skip-runtime-validation',
  ])
}

test('runtime pruning keeps built files and dependency links while excluding tests and source', async () => {
  assert.equal(isExcludedRuntimePath('src/index.ts', false), true)
  assert.equal(isExcludedRuntimePath('lib/index.js', false), false)
  assert.equal(isExcludedRuntimePath('tests/index.js', false), true)

  const fixture = await createFixture()
  const output = join(fixture.root, 'runtime')
  const result = await packageFixture(fixture, output)
  assert.match(result.stdout, /size .* bytes/u)

  await assert.rejects(lstat(join(output, 'apps/cli/src')))
  await assert.rejects(lstat(join(output, 'apps/cli/tests')))
  await assert.rejects(lstat(join(output, 'apps/cli/scripts')))
  await assert.rejects(lstat(join(output, 'apps/cli/README.md')))
  await assert.rejects(lstat(join(output, 'apps/cli/lib/bin.js.map')))
  assert.equal(await readFile(join(output, 'apps/cli/config/profile.yml'), 'utf8'), 'profile: web\n')
  assert.equal(await readFile(join(output, 'packages/core/example/lib/index.js'), 'utf8'), 'export const ok = true\n')
  await assert.rejects(lstat(join(output, 'packages/core/example/tests')))
  await assert.rejects(lstat(join(output, 'node_modules/.pnpm/unused@1.0.0')))

  const workspaceLink = join(output, 'apps/cli/node_modules/@deepseek-ai/dsh-example')
  assert.equal((await lstat(workspaceLink)).isSymbolicLink(), true)
  assert.equal(await readlink(workspaceLink), '../../../../packages/core/example')
  assert.equal(await readFile(join(output, 'node_modules/.pnpm/zod@1.0.0/node_modules/zod/index.js'), 'utf8'), 'export {}\n')
  assert.equal((await lstat(join(output, 'bin/node'))).mode & 0o111, 0o111)
  assert.equal((await lstat(join(output, 'deploy/pqagent-web/target-server/start.sh'))).mode & 0o111, 0o111)
  await assert.rejects(lstat(join(output, 'deploy/pqagent-web/tests')))
  await assert.rejects(lstat(join(output, 'deploy/pqagent-web/target-server/tests')))
  await assert.rejects(lstat(join(output, 'deploy/pqagent-web/README.md')))
  assert.equal((await readdir(join(output, 'packages/cryptanalysis/skill-cryptanalysis/assets'))).length, 12)
  assert.equal(await readFile(join(
    output,
    'packages/cryptanalysis/skill-cryptanalysis/assets',
    EXPECTED_SKILL_NAMES[0],
    'examples/demo.ts',
  ), 'utf8'), 'example\n')
  await assert.rejects(lstat(join(
    output,
    'packages/cryptanalysis/skill-cryptanalysis/assets',
    EXPECTED_SKILL_NAMES[0],
    'tests',
  )))
})

test('export creates a protected manifest bundle and refuses accidental replacement', async () => {
  const fixture = await createFixture()
  const output = join(fixture.root, 'bundle')
  const exported = await createBundle(fixture, output)
  assert.match(exported.stdout, /total .*bytes/u)
  assert.equal(exported.stdout.includes('SECRET-MUST-NOT-APPEAR'), false)
  assert.equal(exported.stderr.includes('SECRET-MUST-NOT-APPEAR'), false)
  assert.equal((await lstat(output)).mode & 0o777, 0o700)
  assert.equal((await lstat(join(output, 'MANIFEST.sha256'))).mode & 0o777, 0o600)
  assert.equal((await lstat(join(output, 'image/image.tar.gz'))).mode & 0o777, 0o600)
  for (const member of ['roles/runtime.tar', 'roles/config.tar', 'roles/state.tar', 'roles/workspace.tar']) {
    assert.equal((await lstat(join(output, member))).mode & 0o777, 0o600)
  }
  for (const file of ['import-bundle.sh', 'start.sh', 'apply-chat-nginx.sh', 'rollback.sh', 'chat.cryptollm.net.conf']) {
    await lstat(join(output, 'scripts', file))
  }
  const stateListing = (await run('tar', ['-tf', join(output, 'roles/state.tar')])).stdout
  const workspaceListing = (await run('tar', ['-tf', join(output, 'roles/workspace.tar')])).stdout
  assert.equal(stateListing.includes('login-url.txt'), false)
  assert.equal(workspaceListing.includes('login-url.txt'), false)
  const verify = await run('bash', [join(output, 'scripts/import-bundle.sh'), '--bundle', output, '--verify-only'])
  assert.match(verify.stdout, /verify-only PASS/u)

  await assert.rejects(createBundle(fixture, output), error => {
    assert.match(error.stderr, /not empty; pass --force/u)
    return true
  })
})

test('import restores into a rehearsal root, validates the image-independent runtime, and preserves forced backups', async () => {
  const fixture = await createFixture()
  const output = join(fixture.root, 'bundle')
  await createBundle(fixture, output)
  const target = join(fixture.root, 'target')

  const imported = await run('bash', [
    IMPORT_BUNDLE,
    '--bundle', output,
    '--target-root', target,
    '--skip-docker',
  ])
  assert.match(imported.stdout, /runtime, config, state, workspace, Node 24, Landlock, and 12 skills validated/u)
  const runtime = join(target, 'opt/crypto-harness')
  const config = join(target, 'srv/pqagent/config')
  const state = join(target, 'srv/pqagent/state')
  const workspace = join(target, 'srv/pqagent/workspace')
  assert.equal((await lstat(join(runtime, 'bin/node'))).mode & 0o111, 0o111)
  assert.equal((await lstat(config)).mode & 0o777, 0o700)
  assert.equal((await lstat(join(config, 'api-key'))).mode & 0o777, 0o600)
  assert.equal((await lstat(state)).mode & 0o777, 0o700)
  assert.equal((await lstat(join(workspace, 'input'))).mode & 0o777, 0o700)
  assert.equal((await lstat(join(workspace, 'results'))).mode & 0o777, 0o700)

  await assert.rejects(run('bash', [
    IMPORT_BUNDLE,
    '--bundle', output,
    '--target-root', target,
    '--skip-docker',
  ]), error => {
    assert.match(error.stderr, /destination is not empty/u)
    return true
  })

  const forced = await run('bash', [
    IMPORT_BUNDLE,
    '--bundle', output,
    '--target-root', target,
    '--skip-docker',
    '--force',
  ])
  assert.match(forced.stderr, /kept previous config at .*config\.preimport-/u)
  const parentEntries = await readdir(join(target, 'srv/pqagent'))
  assert.ok(parentEntries.some(name => /^config\.preimport-/u.test(name)))
})

test('nginx template is a direct WebSocket proxy without legacy authentication or response rewriting', async () => {
  const template = await readFile(join(TARGET_SERVER, 'chat.cryptollm.net.conf'), 'utf8')
  assert.equal(/auth_request|sub_filter|@cryptollm_|openwebui/iu.test(template), false)
  assert.match(template, /location \^~ \/\.well-known\/acme-challenge\//u)
  assert.match(template, /root \/www\/wwwroot\/pqagent\.cryptollm\.net;/u)
  assert.match(template, /return 301 https:\/\/chat\.cryptollm\.net\$request_uri;/u)
  assert.match(template, /\/etc\/letsencrypt\/live\/chat\.cryptollm\.net\/fullchain\.pem/u)
  assert.match(template, /proxy_pass http:\/\/127\.0\.0\.1:18090;/u)
  assert.match(template, /proxy_set_header Host \$host;/u)
  assert.match(template, /proxy_set_header Upgrade \$http_upgrade;/u)
  assert.match(template, /proxy_set_header Connection \$pqagent_connection_upgrade;/u)
  assert.match(template, /proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;/u)
  assert.match(template, /proxy_buffering off;/u)
  assert.match(template, /proxy_cache off;/u)
  assert.match(template, /proxy_read_timeout 3600s;/u)
  assert.match(template, /client_max_body_size 0;/u)
})

test('target launcher keeps the approved container isolation, mounts, and environment names', async () => {
  const start = await readFile(join(TARGET_SERVER, 'start.sh'), 'utf8')
  const lib = await readFile(join(TARGET_SERVER, 'lib.sh'), 'utf8')
  for (const required of [
    '--init',
    '--cap-drop ALL',
    '--security-opt no-new-privileges:true',
    '--shm-size 2g',
    '--add-host host.docker.internal:host-gateway',
    '--restart unless-stopped',
    '127.0.0.1:${PORT}:${PORT}',
    '"$APP_ROOT:/opt/crypto-harness:ro"',
    '"$CONFIG_DIR:/config:ro"',
    '"$STATE_DIR:/state:rw"',
    '"$INPUT_DIR:/workspace/input:ro"',
    '"$RESULTS_DIR:/workspace/results:rw"',
    '--entrypoint /opt/crypto-harness/bin/node',
    'PQAGENT_REPO=/opt/crypto-harness',
    'PQAGENT_NODE_BIN=/opt/crypto-harness/bin/node',
    'PQAGENT_SERVE_PORT=${PORT}',
    'PQAGENT_PUBLIC_URL=${PUBLIC_URL}',
    'PQAGENT_TRUSTED_HOSTS=${TRUSTED_HOSTS}',
    'PQAGENT_PROMPT_FILE=/opt/crypto-harness/deploy/pqagent-web/prompt.txt',
    'PYTHONDONTWRITEBYTECODE=1',
  ]) {
    assert.equal(start.includes(required), true, `start.sh is missing ${required}`)
  }
  assert.match(lib, /PORT="\$\{PORT:-18090\}"/u)
  assert.match(lib, /chat\.cryptollm\.net,pqagent\.cryptollm\.net,8\.137\.78\.198/u)
  assert.equal(start.includes('PQAGENT_API_KEY='), false)
})

async function fakeNginx(root) {
  const binary = join(root, 'nginx')
  const log = join(root, 'nginx.log')
  await executable(binary, `#!/bin/sh
printf '%s\\n' "$*" >> "$FAKE_NGINX_LOG"
if [ "$1" = -t ] && [ "\${FAKE_NGINX_FAIL_TEST:-}" = 1 ]; then exit 1; fi
if [ "$1" = -s ] && [ "\${FAKE_NGINX_FAIL_RELOAD:-}" = 1 ]; then exit 1; fi
exit 0
`)
  return { binary, log }
}

test('nginx apply backs up, installs, and restores the original when validation fails', async () => {
  const root = await temporaryDirectory('pqagent-nginx-apply-')
  const config = join(root, 'conf.d/chat.cryptollm.net.conf')
  const backups = join(root, 'backups')
  await write(config, 'old configuration\n')
  const fake = await fakeNginx(root)
  const env = {
    ...process.env,
    FAKE_NGINX_LOG: fake.log,
    PQAGENT_NGINX_CONFIG: config,
    PQAGENT_NGINX_BACKUP_ROOT: backups,
    PQAGENT_NGINX_BIN: fake.binary,
  }

  await run('bash', [join(TARGET_SERVER, 'apply-chat-nginx.sh'), '--test-mode'], { env })
  assert.match(await readFile(config, 'utf8'), /proxy_pass http:\/\/127\.0\.0\.1:18090;/u)
  const firstLog = await readFile(fake.log, 'utf8')
  assert.match(firstLog, /-t/u)
  assert.match(firstLog, /-s reload/u)
  assert.equal((await readdir(backups)).some(name => /^chat\.cryptollm\.net\.conf\.\d{8}T\d{6}Z(?:-\d{3})?\.bak$/u.test(name)), true)

  await write(config, 'current configuration\n')
  assert.equal((await readFile(config, 'utf8')), 'current configuration\n')
  const failEnv = { ...env, FAKE_NGINX_FAIL_TEST: '1', FAKE_NGINX_LOG: `${fake.log}.failure` }
  failEnv.FAKE_NGINX_LOG = join(root, 'nginx-failure.log')
  await assert.rejects(run('bash', [join(TARGET_SERVER, 'apply-chat-nginx.sh'), '--test-mode'], { env: failEnv }), error => {
    assert.match(error.stderr, /restoring backup/u)
    return true
  })
  assert.equal(await readFile(config, 'utf8'), 'current configuration\n')
})

test('nginx rollback restores the latest backup and restores current state on reload failure', async () => {
  const root = await temporaryDirectory('pqagent-nginx-rollback-')
  const config = join(root, 'conf.d/chat.cryptollm.net.conf')
  const backups = join(root, 'backups')
  await write(config, 'new generated configuration\n')
  await write(join(backups, 'chat.cryptollm.net.conf.20260101T000000Z.bak'), 'first old configuration\n', 0o600)
  await write(join(backups, 'chat.cryptollm.net.conf.20260102T000000Z.bak'), 'latest old configuration\n', 0o600)
  const fake = await fakeNginx(root)
  const baseEnv = {
    ...process.env,
    FAKE_NGINX_LOG: fake.log,
    PQAGENT_NGINX_CONFIG: config,
    PQAGENT_NGINX_BACKUP_ROOT: backups,
    PQAGENT_NGINX_BIN: fake.binary,
  }

  await run('bash', [join(TARGET_SERVER, 'rollback.sh'), '--test-mode'], { env: baseEnv })
  assert.equal(await readFile(config, 'utf8'), 'latest old configuration\n')

  await write(config, 'newer generated configuration\n')
  await assert.rejects(run('bash', [join(TARGET_SERVER, 'rollback.sh'), '--test-mode'], {
    env: { ...baseEnv, FAKE_NGINX_FAIL_RELOAD: '1', FAKE_NGINX_LOG: join(root, 'reload-failure.log') },
  }), error => {
    assert.match(error.stderr, /reload failed; restoring/u)
    return true
  })
  assert.equal(await readFile(config, 'utf8'), 'newer generated configuration\n')
})

test('import refuses a Docker data-root with less than 25 GiB without invoking image load', async () => {
  const fixture = await createFixture()
  const output = join(fixture.root, 'bundle')
  await createBundle(fixture, output)
  const target = join(fixture.root, 'target')
  const fakeBin = join(fixture.root, 'mock-bin')
  await executable(join(fakeBin, 'docker'), `#!/bin/sh
if [ "\${1:-}" = version ]; then printf '28.0.0\\n'; exit 0; fi
if [ "\${1:-}" = info ]; then printf '/data/docker\\n'; exit 0; fi
printf 'unexpected docker invocation: %s\\n' "$*" >&2
exit 97
`)
  await executable(join(fakeBin, 'df'), `#!/bin/sh
printf 'Filesystem 1024-blocks Used Available Capacity Mounted on\\n'
printf '/dev/mock 1000000 900000 100000 90%% /data/docker\\n'
`)
  await assert.rejects(run('bash', [
    IMPORT_BUNDLE,
    '--bundle', output,
    '--target-root', target,
  ], {
    env: { ...process.env, PATH: `${fakeBin}:${process.env.PATH}` },
  }), error => {
    assert.match(error.stderr, /\/data\/docker has 0\.1 GiB available; at least 25 GiB is required/u)
    assert.match(error.stderr, /will not resize storage/u)
    return true
  })
  await assert.rejects(lstat(target))
})
