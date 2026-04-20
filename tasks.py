from invoke import Context, Exit, Failure, Result, task


@task
def backend(c: Context) -> None:
    """Start the backend server (FastAPI)"""
    c.run("uv run --directory apps/backend uvicorn --host 0.0.0.0 --reload --app-dir src main:app --port 8000")


@task
def worker(c: Context) -> None:
    """Run the background worker"""
    c.run("uv run watchfiles 'uv run apps/worker/src/main.py' apps/worker/src core/src")


@task
def frontend(c: Context) -> None:
    """Run the frontend (Next.js)"""
    with c.cd("apps/frontend"):
        c.run("pnpm dev")


@task
def install_all(c: Context) -> None:
    """Install all dependencies"""
    c.run("uv sync --all-packages")
    with c.cd("apps/frontend"):
        c.run("pnpm install")


def exec_command(c: Context, command: str) -> int | None:
    res: Result | None = None
    try:
        res = c.run(command, pty=True, warn=True)
        return res.exited
    except Failure:
        raise
    finally:
        msg = "\nDone"
        msg += f" — exit code: {res.exited}" if res else " — command never started"
        print(msg)  # noqa: T201


def check_exit_codes(exit_codes: list[int | None]) -> None:
    for exit_code in exit_codes:
        if exit_code is not None and exit_code > 0:
            raise Exit(code=exit_code)


@task
def lint(c: Context, fix: bool = False) -> None:
    """Run linters"""
    format_command = "uv run ruff format ."
    check_command = "uv run ruff check ."
    if fix:
        check_command += " --fix"
    if not fix:
        format_command += " --check"
    exit_codes = []
    exit_codes.append(exec_command(c, format_command))
    exit_codes.append(exec_command(c, check_command))
    check_exit_codes(exit_codes)


@task
def typecheck(c: Context) -> None:
    """Run type checkers"""
    exit_codes = []
    exit_codes.append(exec_command(c, "uv run mypy --explicit-package-bases apps/backend/src"))
    exit_codes.append(exec_command(c, "uv run mypy core/src"))
    check_exit_codes(exit_codes)


@task
def test(c: Context) -> None:
    """Run tests"""
    c.run("uv run pytest tests/ -v")
