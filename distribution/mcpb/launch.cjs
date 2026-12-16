// Select a bundled executable. No downloads and no shell.
const {spawn} = require('node:child_process')
const {join} = require('node:path')
const target = {
  'darwin-arm64':'aarch64-apple-darwin',
  'darwin-x64':'x86_64-apple-darwin',
  'win32-x64':'x86_64-pc-windows-msvc',
  'linux-x64':'x86_64-unknown-linux-musl',
  'linux-arm64':'aarch64-unknown-linux-musl'
}[process.platform + '-' + process.arch]
if (!target) throw Error('Unsupported Cadproof platform')
const exe = join(__dirname, target, process.platform === 'win32' ? 'cadproof.exe' : 'cadproof')
const child = spawn(exe, ['mcp'], {stdio:'inherit'})
for (const sig of ['SIGINT','SIGTERM']) process.on(sig, () => child.kill(sig))
child.on('error', e => { console.error(e.message); process.exitCode = 1 })
child.on('exit', code => {process.exitCode = code ?? 1})
