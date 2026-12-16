#!/usr/bin/env node

const { spawn } = require("node:child_process");
const os = require("node:os");
const { localdiveVersion } = require("../package.json");

function buildCommand(tool, version, args) {
  const wheelUrl = `https://github.com/EschatiaLabs/localdive/releases/download/v${version}/localdive-${version}-py3-none-any.whl`;
  const requirement = `localdive[all] @ ${wheelUrl}`;

  switch (tool) {
    case "uvx":
      return {
        command: "uvx",
        args: ["--from", requirement, "localdive", ...args],
      };
    case "uv":
      return {
        command: "uv",
        args: ["tool", "run", "--from", requirement, "localdive", ...args],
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
      process.stderr.write(
        "localdive needs uv to run.\n" +
          "Install uv: https://docs.astral.sh/uv/getting-started/installation/\n",
      );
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

    const onSigint = () => child.kill("SIGINT");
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

module.exports = { buildCommand };

if (require.main === module) {
  main();
}
