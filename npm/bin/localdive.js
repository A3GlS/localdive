#!/usr/bin/env node

const { spawn } = require("node:child_process");
const os = require("node:os");
const path = require("node:path");
const { localdiveVersion } = require("../package.json");

// localdive needs Python 3.11. uv uses an installed one or downloads it, whatever the system has.
const PYTHON = ["--python", ">=3.11"];

// Leaves out a package that Intel Macs would have to compile. The file says why.
const MAC_OVERRIDES = ["--overrides", path.join(__dirname, "overrides.txt")];

function installHelp(platform) {
  const command =
    platform === "win32"
      ? 'powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"'
      : "curl -LsSf https://astral.sh/uv/install.sh | sh";
  return (
    "localdive needs uv, which installs Python and everything else it uses.\n" +
    `Install uv: ${command}\n` +
    "Then open a new terminal and run the same command again. " +
    "Other ways: https://docs.astral.sh/uv/getting-started/installation/\n"
  );
}

function buildCommand(tool, version, args, platform = process.platform) {
  const wheelUrl = `https://github.com/EschatiaLabs/localdive/releases/download/v${version}/localdive-${version}-py3-none-any.whl`;
  const requirement = `localdive[all] @ ${wheelUrl}`;
  const options = platform === "darwin" ? [...PYTHON, ...MAC_OVERRIDES] : PYTHON;

  switch (tool) {
    case "uvx":
      return {
        command: "uvx",
        args: [...options, "--from", requirement, "localdive", ...args],
      };
    case "uv":
      return {
        command: "uv",
        args: ["tool", "run", ...options, "--from", requirement, "localdive", ...args],
      };
    case "pipx":
      return {
        command: "pipx",
        args: ["run", "--spec", requirement, "localdive", ...args],
      };
    default:
      throw new TypeError(`Unknown launcher tool: ${tool}`);
  }
}

function main() {
  const args = process.argv.slice(2);
  const tools = ["uvx", "uv", "pipx"];

  function launch(index) {
    if (index === tools.length) {
      process.stderr.write(installHelp(process.platform));
      process.exitCode = 1;
      return;
    }

    const { command, args: commandArgs } = buildCommand(
      tools[index],
      localdiveVersion,
      args,
    );
    const child = spawn(command, commandArgs, { stdio: "inherit", shell: false });
    let finished = false;

    // Ctrl+C in a terminal already reaches the child. A second signal would interrupt its clean-up.
    const onSigint = () => {
      if (!process.stdin.isTTY) child.kill("SIGINT");
    };
    const onSigterm = () => child.kill("SIGTERM");
    process.on("SIGINT", onSigint);
    process.on("SIGTERM", onSigterm);

    const finish = (callback) => {
      if (finished) return;
      finished = true;
      process.removeListener("SIGINT", onSigint);
      process.removeListener("SIGTERM", onSigterm);
      callback();
    };

    child.once("error", (error) => {
      finish(() => {
        if (error.code === "ENOENT") {
          launch(index + 1);
          return;
        }
        process.stderr.write(`localdive: ${error.message}\n`);
        process.exitCode = 1;
      });
    });

    child.once("exit", (code, signal) => {
      finish(() => {
        if (code !== null) {
          process.exitCode = code;
        } else if (signal !== null) {
          process.exitCode = 128 + os.constants.signals[signal];
        } else {
          process.exitCode = 1;
        }
      });
    });
  }

  launch(0);
}

module.exports = { buildCommand, installHelp };

if (require.main === module) {
  main();
}
