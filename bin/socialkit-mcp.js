#!/usr/bin/env node
"use strict";

// npm launcher for the Python Social Media MCP server.
// On first run it creates a private virtual environment under ~/.social-mcp/runtime,
// installs the Python dependencies, then starts server.py with stdio inherited.

const { spawn, spawnSync } = require("node:child_process");
const crypto = require("node:crypto");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const ROOT = path.resolve(__dirname, "..");
const SERVER = path.join(ROOT, "server.py");
const LINKEDIN_WORKSPACE = path.join(ROOT, "linkedin_workspace.py");
const REQUIREMENTS = path.join(ROOT, "requirements.txt");
const LINKEDIN_REQUIREMENTS = path.join(ROOT, "requirements-linkedin.txt");
const RUNTIME = process.env.SOCIAL_MCP_RUNTIME_DIR || path.join(os.homedir(), ".social-mcp", "runtime");
const STAMP = path.join(RUNTIME, "requirements.sha256");
const MIN_PYTHON = [3, 12];

function fail(message) {
  console.error(`[socialkit-mcp] ${message}`);
  process.exit(1);
}

function venvPython() {
  return process.platform === "win32"
    ? path.join(RUNTIME, "Scripts", "python.exe")
    : path.join(RUNTIME, "bin", "python");
}

function candidates() {
  const list = [];
  if (process.env.SOCIAL_MCP_PYTHON) list.push([process.env.SOCIAL_MCP_PYTHON, []]);
  if (process.platform === "win32") {
    list.push(["python", []], ["py", ["-3"]], ["python3", []]);
  } else {
    list.push(["python3", []], ["python", []]);
  }
  return list;
}

function probe(command, args) {
  const result = spawnSync(command, [...args, "-c", "import sys; print(sys.executable); print('%d.%d' % sys.version_info[:2])"], {
    encoding: "utf8",
    windowsHide: true,
  });
  if (result.error || result.status !== 0) return null;
  const [executable, version] = result.stdout.trim().split(/\r?\n/);
  if (!executable || !version) return null;
  const [major, minor] = version.split(".").map(Number);
  return { executable, version, supported: major === MIN_PYTHON[0] && minor >= MIN_PYTHON[1] };
}

function findPython() {
  let tooOld = null;
  for (const [command, args] of candidates()) {
    const found = probe(command, args);
    if (found && found.supported) return found;
    if (found && !tooOld) tooOld = found;
  }
  if (tooOld) {
    fail(`Python ${tooOld.version} found at ${tooOld.executable}, but ${MIN_PYTHON.join(".")} or newer is required.`);
  }
  fail(`Python ${MIN_PYTHON.join(".")}+ was not found on PATH. Install it from https://www.python.org/downloads/ or set SOCIAL_MCP_PYTHON.`);
}

function digest(file) {
  return crypto.createHash("sha256").update(fs.readFileSync(file)).digest("hex");
}

function run(command, args) {
  // stdout belongs to the MCP transport, including during first-run installation.
  const result = spawnSync(command, args, { stdio: ["ignore", process.stderr, process.stderr], windowsHide: true });
  if (result.error) fail(`Could not run ${command}: ${result.error.message}`);
  if (result.status !== 0) fail(`${path.basename(command)} ${args.join(" ")} failed with exit code ${result.status}.`);
}

function ensureRuntime(base, workspaceMode) {
  const python = venvPython();
  const requirements = workspaceMode ? LINKEDIN_REQUIREMENTS : REQUIREMENTS;
  // The workspace requirements include the base ones, so a workspace runtime also serves
  // --worker and --connect. Without this, alternating modes reinstalls on every launch.
  const full = `${digest(REQUIREMENTS)}+${digest(LINKEDIN_REQUIREMENTS)}:${base.version}`;
  const stamp = workspaceMode ? full : `${digest(REQUIREMENTS)}:${base.version}`;
  const current = fs.existsSync(STAMP) ? fs.readFileSync(STAMP, "utf8").trim() : "";
  if (fs.existsSync(python) && (current === stamp || current === full)) return python;

  fs.mkdirSync(RUNTIME, { recursive: true });
  console.error(`[socialkit-mcp] Preparing the Python runtime in ${RUNTIME} (first run only)...`);
  if (!fs.existsSync(python)) run(base.executable, ["-m", "venv", RUNTIME]);
  run(python, ["-m", "pip", "install", "--disable-pip-version-check", "-r", requirements]);
  fs.writeFileSync(STAMP, stamp);
  return python;
}

function main() {
  const base = findPython();
  const args = process.argv.slice(2);
  const workspaceMode = args[0] === "--workspace";
  if (workspaceMode) args.shift();
  const python = ensureRuntime(base, workspaceMode);
  const child = spawn(python, [workspaceMode ? LINKEDIN_WORKSPACE : SERVER, ...args], {
    cwd: ROOT,
    stdio: "inherit",
    windowsHide: true,
    env: { ...process.env, PYTHONUTF8: "1" },
  });
  child.on("error", (error) => fail(`Could not start the MCP server: ${error.message}`));
  child.on("exit", (code, signal) => {
    if (signal) {
      process.kill(process.pid, signal);
      return;
    }
    process.exit(code === null ? 1 : code);
  });
  for (const signal of ["SIGINT", "SIGTERM"]) {
    process.on(signal, () => child.kill(signal));
  }
}

main();
