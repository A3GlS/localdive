const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

const packageJson = require("../package.json");
const { buildCommand, installHelp } = require("../bin/localdive.js");

const launcherPath = path.join(__dirname, "..", "bin", "localdive.js");
const userArgs = ["mcp", "--allow-risky", "argument with a space"];
const wheelUrl = `https://github.com/EschatiaLabs/localdive/releases/download/v${packageJson.localdiveVersion}/localdive-${packageJson.localdiveVersion}-py3-none-any.whl`;
const requirement = `localdive[all] @ ${wheelUrl}`;
const commandCases = [
  {
    tool: "uvx",
    command: "uvx",
    args: ["--python", ">=3.11", "--from", requirement, "localdive", ...userArgs],
    exitCode: 23,
  },
  {
    tool: "uv",
    command: "uv",
    args: [
      "tool",
      "run",
      "--python",
      ">=3.11",
      "--from",
      requirement,
      "localdive",
      ...userArgs,
    ],
    exitCode: 24,
  },
  {
    tool: "pipx",
    command: "pipx",
    args: ["run", "--spec", requirement, "localdive", ...userArgs],
    exitCode: 25,
  },
];

for (const { tool, command, args, exitCode } of commandCases) {
  test(`buildCommand builds ${tool} and preserves user arguments`, () => {
    assert.deepStrictEqual(buildCommand(tool, packageJson.localdiveVersion, userArgs, "linux"), {
      command,
      args,
    });
  });

  test(
    `${tool} runs with inherited stdout and returns its exit code`,
    { skip: process.platform === "win32" },
    (t) => {
      const tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "localdive-npm-"));
      t.after(() => fs.rmSync(tempDir, { recursive: true, force: true }));

      const argsFile = path.join(tempDir, "args.txt");
      const fakePath = path.join(tempDir, tool);
      const script = `#!/bin/sh
printf '%s\\n' "$@" > "$LOCALDIVE_ARGS_FILE"
printf '${tool} fake stdout\\n'
exit ${exitCode}
`;
      fs.writeFileSync(fakePath, script, { mode: 0o755 });

      const result = spawnSync(process.execPath, [launcherPath, ...userArgs], {
        env: { ...process.env, PATH: tempDir, LOCALDIVE_ARGS_FILE: argsFile },
        encoding: "utf8",
      });

      assert.ifError(result.error);
      assert.strictEqual(result.status, exitCode);
      assert.strictEqual(result.stdout, `${tool} fake stdout\n`);
      assert.strictEqual(result.stderr, "");
      assert.strictEqual(fs.readFileSync(argsFile, "utf8"), `${args.join("\n")}\n`);
    },
  );
}

test("npm and Python wheel versions are independently pinned", () => {
  const pyprojectPath = path.join(__dirname, "..", "..", "pyproject.toml");
  const pyproject = fs.readFileSync(pyprojectPath, "utf8");
  const match = pyproject.match(/^version = "([^"]+)"$/m);

  assert.ok(match, "pyproject.toml has a version line");
  assert.strictEqual(packageJson.version, "0.1.1");
  assert.strictEqual(packageJson.localdiveVersion, match[1]);
});

test("an empty PATH reports the uv install page on stderr", () => {
  const result = spawnSync(process.execPath, [launcherPath, "mcp"], {
    env: { ...process.env, PATH: "" },
    encoding: "utf8",
  });

  assert.ifError(result.error);
  assert.strictEqual(result.status, 1);
  assert.strictEqual(result.stdout, "");
  assert.ok(result.stderr.includes("localdive needs uv"));
  assert.ok(
    result.stderr.includes("https://docs.astral.sh/uv/getting-started/installation/"),
  );
  assert.strictEqual(result.stderr, installHelp(process.platform));
});

test("the install command fits the system", () => {
  assert.match(installHelp("win32"), /powershell .*install\.ps1/);
  assert.match(installHelp("darwin"), /curl .*install\.sh/);
  assert.match(installHelp("linux"), /curl .*install\.sh/);
});

test("macOS gets the overrides that keep Intel Macs from compiling cryptography", () => {
  const file = path.join(path.dirname(launcherPath), "overrides.txt");
  for (const tool of ["uvx", "uv"]) {
    const { args } = buildCommand(tool, packageJson.localdiveVersion, userArgs, "darwin");
    assert.strictEqual(args[args.indexOf("--overrides") + 1], file);
    assert.ok(args.indexOf("--overrides") < args.indexOf("localdive"));
  }
  assert.match(fs.readFileSync(file, "utf8"), /^cryptography; .*x86_64/m);
});
