"""Prevent Python subprocesses from polluting verified deployments."""

import ast
import os
import subprocess
import sys
import tempfile
import unittest

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EXPECTED = {
    "operations/cumulative/cumulative.py": 2,
    "euclid/euclid_daily.py": 1,
}


def interpreter_commands(root):

    commands = []

    for path in sorted((root / "deploy").rglob("*.py")):

        tree = ast.parse(
            path.read_text(),
            filename=str(path),
        )

        for node in ast.walk(tree):

            if not isinstance(node, (ast.List, ast.Tuple)):
                continue

            if not node.elts:
                continue

            first = node.elts[0]

            if (
                isinstance(first, ast.Attribute)
                and first.attr == "executable"
                and isinstance(first.value, ast.Name)
                and first.value.id == "sys"
            ):

                commands.append((
                    path.relative_to(
                        root / "deploy"
                    ).as_posix(),
                    node.lineno,
                    node.elts[1:],
                ))

    return commands


class DeploymentImmutabilityTests(unittest.TestCase):

    def test_explicit_python_commands_disable_bytecode(self):

        commands = interpreter_commands(ROOT)

        inventory = {}

        for name, line, arguments in commands:

            inventory[name] = inventory.get(name, 0) + 1

            with self.subTest(file=name, line=line):

                self.assertTrue(arguments)

                self.assertIsInstance(
                    arguments[0], ast.Constant
                )

                self.assertEqual(
                    arguments[0].value, "-B"
                )

        self.assertEqual(inventory, EXPECTED)

    def test_child_import_preserves_source_inventory(self):

        commands = interpreter_commands(ROOT)

        self.assertEqual(len(commands), 3)

        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("PYTHON")
        }

        for name, line, arguments in commands:

            with self.subTest(file=name, line=line):

                flags = []

                for argument in arguments:

                    if not isinstance(argument, ast.Constant):
                        break

                    value = argument.value

                    if not isinstance(value, str):
                        break

                    if not value.startswith("-"):
                        break

                    flags.append(value)

                with tempfile.TemporaryDirectory() as temporary:

                    root = Path(temporary)

                    (root / "local_module.py").write_text(
                        "VALUE = 42\n"
                    )

                    script = root / "child.py"

                    script.write_text(
                        "import local_module\n"
                        "assert local_module.VALUE == 42\n"
                    )

                    before = {
                        p.relative_to(root).as_posix():
                            p.read_bytes()
                        for p in root.rglob("*")
                        if p.is_file()
                    }

                    result = subprocess.run(
                        [sys.executable, *flags, str(script)],
                        cwd=root,
                        env=environment,
                        capture_output=True,
                        text=True,
                        timeout=15,
                    )

                    self.assertEqual(
                        result.returncode, 0, result.stderr
                    )

                    after = {
                        p.relative_to(root).as_posix():
                            p.read_bytes()
                        for p in root.rglob("*")
                        if p.is_file()
                    }

                    self.assertEqual(before, after)

                    self.assertFalse(
                        list(root.rglob("__pycache__"))
                    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
