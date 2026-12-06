"""Read project run configurations and resolve process arguments."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import sys


CONFIG_NAME = ".mervive-run.json"
VARIABLE = re.compile(r"\$\{([^}]+)\}")
STARTER = {
    "configurations": [
        {
            "name": "Example command",
            "program": "powershell.exe",
            "args": ["-NoProfile", "-Command", "Write-Output 'Hello from Mervive Code'"],
            "cwd": "${workspaceFolder}",
        }
    ]
}


@dataclass
class Command:
    argv: list[str]
    cwd: Path
    env: dict[str, str] | None = None


def named_entries(entries, label):
    if not isinstance(entries, list):
        raise ValueError(f"{label} must be an array.")
    result = {}
    for entry in entries:
        name = entry.get("name") if isinstance(entry, dict) else None
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Every entry in {label} needs a name.")
        if name in result:
            raise ValueError(f"Duplicate name in {label}: {name}")
        result[name] = entry
    return result


def read_config(folder):
    try:
        config = json.loads((folder / CONFIG_NAME).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}, {}
    if not isinstance(config, dict):
        raise ValueError(f"{CONFIG_NAME} must contain a JSON object.")
    configurations = named_entries(config.get("configurations", []), "configurations")
    tasks = named_entries(config.get("tasks", []), "tasks")
    return configurations, tasks


def python_program():
    executable = Path(sys.executable)
    if executable.name.lower() == "pythonw.exe":
        return executable.with_name("python.exe")
    return executable


def active_command(path):
    if path is None or not path.is_file():
        return None
    suffix = path.suffix.lower()
    prefixes = {
        ".py": [str(python_program()), "-u"],
        ".pyw": [str(python_program()), "-u"],
        ".js": ["node.exe"], ".mjs": ["node.exe"], ".cjs": ["node.exe"],
        ".ps1": ["powershell.exe", "-NoProfile", "-File"],
        ".exe": [], ".cmd": [], ".bat": [],
    }
    prefix = prefixes.get(suffix)
    if prefix is None:
        return None
    return Command([*prefix, str(path)], path.parent)


def resolve_command(entry, folder, active_file):
    variables = {"workspaceFolder": str(folder), "python": str(python_program())}
    if active_file is not None:
        variables.update(file=str(active_file), fileDirname=str(active_file.parent))

    def substitute(match):
        name = match[1]
        if name.startswith("env:") and name[4:] in os.environ:
            return os.environ[name[4:]]
        if name in variables:
            return variables[name]
        raise ValueError(f"Run variable has no value: {match[0]}")

    def expand(value, field):
        if not isinstance(value, str) or "\0" in value:
            raise ValueError(f"{field} must be a string without null characters.")
        return VARIABLE.sub(substitute, value)

    program = expand(entry.get("program"), "program")
    if not program.strip():
        raise ValueError("program must name an executable.")
    raw_args = entry.get("args", [])
    if not isinstance(raw_args, list):
        raise ValueError("args must be an array of strings.")
    arguments = [expand(value, "args") for value in raw_args]
    raw_cwd = expand(entry.get("cwd", "${workspaceFolder}"), "cwd")
    cwd = (folder / raw_cwd).resolve()

    raw_env = entry.get("env", {})
    if not isinstance(raw_env, dict):
        raise ValueError("env must be an object with string values.")
    env = None
    if raw_env:
        env = dict(os.environ)
        for key, value in raw_env.items():
            if not key or "=" in key or "\0" in key:
                raise ValueError(f"Invalid environment variable name: {key!r}")
            env[key.upper()] = expand(value, f"env.{key}")

    if "/" in program or "\\" in program or Path(program).drive:
        program = str((cwd / program).resolve())
    return Command([program, *arguments], cwd, env)


def resolve_run(entry, tasks, folder, active_file):
    command = resolve_command(entry, folder, active_file)
    task_name = entry.get("preLaunchTask")
    if task_name is None:
        return command, None
    if not isinstance(task_name, str) or task_name not in tasks:
        raise ValueError(f"Unknown preLaunchTask: {task_name!r}")
    return command, resolve_command(tasks[task_name], folder, active_file)

