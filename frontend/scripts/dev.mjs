import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.resolve(here, '..');
const projectRoot = path.resolve(frontendDir, '..');
const pythonVenv = path.join(projectRoot, '.venv', 'bin', 'python');
const python = process.env.PYTHON || (existsSync(pythonVenv) ? pythonVenv : 'python3');
const apiHealth = 'http://127.0.0.1:8000/health';
let backend;
let vite;
let ownsBackend = false;
let stopping = false;

async function backendReady() {
  try {
    const response = await fetch(apiHealth, { signal: AbortSignal.timeout(1500) });
    return response.ok;
  } catch {
    return false;
  }
}

function stop() {
  if (stopping) return;
  stopping = true;
  if (vite && vite.exitCode === null) vite.kill('SIGINT');
  if (ownsBackend && backend && backend.exitCode === null) backend.kill('SIGINT');
}

process.on('SIGINT', stop);
process.on('SIGTERM', stop);

if (!(await backendReady())) {
  console.log('\n[LeafLensAI] Starting your local model + Gemini service...');
  backend = spawn(python, [
    '-m', 'uvicorn', 'app.main:app',
    '--host', '127.0.0.1', '--port', '8000'
  ], { cwd: projectRoot, stdio: 'inherit', env: process.env });
  ownsBackend = true;

  backend.on('error', error => {
    console.error(`[LeafLensAI] Could not start Python: ${error.message}`);
    process.exitCode = 1;
  });

  const startedAt = Date.now();
  let ready = false;
  while (Date.now() - startedAt < 120_000 && !stopping) {
    if (backend.exitCode !== null) break;
    if (await backendReady()) { ready = true; break; }
    await new Promise(resolve => setTimeout(resolve, 900));
  }

  if (!ready) {
    console.error('\n[LeafLensAI] The model service did not become ready. Check the Python output above.');
    stop();
    process.exit(1);
  }
} else {
  console.log('[LeafLensAI] Reusing the model service already running on port 8000.');
}

if (!stopping) {
  console.log('\n[LeafLensAI] Starting the app...\n');
  vite = spawn(process.execPath, [path.join(frontendDir, 'node_modules', 'vite', 'bin', 'vite.js'), '--host', '127.0.0.1'], {
    cwd: frontendDir,
    stdio: 'inherit',
    env: process.env
  });
  vite.on('error', error => {
    console.error(`[LeafLensAI] Could not start Vite: ${error.message}`);
    stop();
    process.exitCode = 1;
  });
  vite.on('exit', code => {
    if (!stopping) stop();
    process.exitCode = code ?? 0;
  });
}

if (backend) {
  backend.on('exit', code => {
    if (!stopping && code !== 0) {
      console.error('[LeafLensAI] The model service stopped.');
      stop();
      process.exitCode = code ?? 1;
    }
  });
}
