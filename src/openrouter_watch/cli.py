from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Annotated, Any, NoReturn, TypeVar

import typer

from . import __version__, secrets
from .errors import AppError, NotFoundError, ValidationError
from .openrouter.client import OpenRouterClient
from .server import run_server
from .services import Services, create_services
from .services.utils import dedupe, to_float

T = TypeVar("T")

app = typer.Typer(
    name="openrouter-watch",
    help=(
        "OpenRouter Watch: local dashboard and agent-friendly CLI for comparing OpenRouter "
        "provider prices and managing model/provider access policies."
    ),
    add_completion=False,
    no_args_is_help=False,
)
models_app = typer.Typer(help="Search the OpenRouter model catalog.")
policies_app = typer.Typer(help="Model & provider access policies.")
keys_app = typer.Typer(help="API key limits.")
quickstarts_app = typer.Typer(help="Quickstart models.")
auth_app = typer.Typer(help="Management key status.")

app.add_typer(models_app, name="models")
app.add_typer(policies_app, name="policies")
app.add_typer(keys_app, name="keys")
app.add_typer(quickstarts_app, name="quickstarts")
app.add_typer(auth_app, name="auth")

JsonOption = Annotated[bool, typer.Option("--json", help="Print a stable JSON envelope.")]


def _version_callback(value: bool | None) -> None:
    if value:
        typer.echo(f"openrouter-watch {__version__}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def root(
    ctx: typer.Context,
    version: Annotated[
        bool | None,
        typer.Option(
            "--version",
            callback=_version_callback,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = None,
    host: Annotated[str | None, typer.Option("--host", help="Host to bind.")] = None,
    port: Annotated[int | None, typer.Option("--port", help="Port to bind.")] = None,
    no_browser: Annotated[
        bool, typer.Option("--no-browser", help="Do not open the browser automatically.")
    ] = False,
    desktop: Annotated[
        bool,
        typer.Option("--desktop", help="Open in a native window (requires pywebview)."),
    ] = False,
) -> None:
    """Start the local dashboard when no subcommand is given."""
    if ctx.invoked_subcommand is None:
        run_server(host=host, port=port, no_browser=no_browser, desktop=desktop)


@app.command("serve")
def serve_command(
    host: Annotated[str | None, typer.Option("--host", help="Host to bind.")] = None,
    port: Annotated[int | None, typer.Option("--port", help="Port to bind.")] = None,
    no_browser: Annotated[
        bool, typer.Option("--no-browser", help="Do not open the browser automatically.")
    ] = False,
    desktop: Annotated[
        bool,
        typer.Option("--desktop", help="Open in a native window (requires pywebview)."),
    ] = False,
) -> None:
    """Start the local dashboard server."""
    run_server(host=host, port=port, no_browser=no_browser, desktop=desktop)


def _emit_json(data: Any) -> None:
    typer.echo(json.dumps({"ok": True, "data": data}, ensure_ascii=False, indent=2))


def _exit_error(exc: AppError, json_output: bool) -> NoReturn:
    if json_output:
        error: dict[str, Any] = {"code": exc.code, "message": exc.message}
        if exc.params:
            error["params"] = exc.params
        typer.echo(
            json.dumps({"ok": False, "error": error}, ensure_ascii=False, indent=2)
        )
    else:
        typer.echo(f"Error [{exc.code}]: {exc.message}", err=True)
    raise typer.Exit(code=exc.exit_code)


async def _with_services(callback: Callable[[Services], Awaitable[T]]) -> T:
    client = OpenRouterClient()
    try:
        return await callback(create_services(client))
    finally:
        await client.aclose()


def _run(callback: Callable[[Services], Awaitable[T]], json_output: bool) -> T:
    try:
        return asyncio.run(_with_services(callback))
    except AppError as exc:
        _exit_error(exc, json_output)
    except Exception as exc:
        _exit_error(AppError("unexpected_error", str(exc) or exc.__class__.__name__), json_output)


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _split_csv(value: str) -> list[str]:
    return dedupe([part.strip() for part in value.split(",") if part.strip()])


def _fmt_price(value: Any, unit: Any = None) -> str:
    num = to_float(value)
    if num is None:
        return "—"
    if num == 0:
        text = "0"
    elif abs(num) >= 1:
        text = f"{num:.2f}"
    else:
        text = f"{num:.8f}".rstrip("0").rstrip(".")
    suffix = str(unit or "")
    if suffix and not suffix.startswith("/"):
        suffix = f" {suffix}"
    return f"${text}{suffix}"


def _fmt_usd(value: Any) -> str:
    num = to_float(value)
    return "—" if num is None else f"${num:.2f}"


def _fmt_pct(value: Any) -> str:
    num = to_float(value)
    return "—" if num is None else f"{num * 100:.1f}%"


def _fmt_uptime(value: Any) -> str:
    num = to_float(value)
    return "—" if num is None else f"{num:.1f}%"


def _fmt_throughput(value: Any) -> str:
    num = to_float(value)
    return "—" if num is None else f"{round(num)} tok/s"


def _fmt_latency(value: Any) -> str:
    num = to_float(value)
    if num is None:
        return "—"
    if num >= 1000:
        return f"{num / 1000:.2f} s"
    return f"{round(num)} ms"


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
    if not rows:
        typer.echo("(none)")
        return
    widths = [len(header) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            if index < len(widths):
                widths[index] = max(widths[index], len(cell))
    typer.echo("  ".join(header.ljust(widths[i]) for i, header in enumerate(headers)))
    typer.echo("  ".join("-" * width for width in widths))
    for row in rows:
        typer.echo(
            "  ".join(
                (row[i] if i < len(row) else "").ljust(widths[i])
                for i in range(len(headers))
            )
        )


def _find_policy(overview: dict[str, Any], target: str) -> dict[str, Any] | None:
    needle = target.strip().lower()
    for raw in _as_list(overview.get("policies")):
        policy = _as_dict(raw)
        if str(policy.get("id") or "") == target.strip():
            return policy
        if str(policy.get("name") or "").strip().lower() == needle:
            return policy
    return None


def _resolve_key_hashes(keys: list[dict[str, Any]], targets: list[str]) -> list[str]:
    hashes: list[str] = []
    for target in targets:
        needle = target.strip().lower()
        match: dict[str, Any] | None = None
        for key in keys:
            if str(key.get("hash") or "") == target.strip():
                match = key
                break
            names = {
                str(key.get("name") or "").strip().lower(),
                str(key.get("label") or "").strip().lower(),
            }
            if needle in names:
                match = key
                break
        if match is None:
            raise NotFoundError(
                "key_not_found",
                f"API key '{target}' was not found.",
                params={"key": target},
            )
        key_hash = str(match.get("hash") or "")
        if key_hash and key_hash not in hashes:
            hashes.append(key_hash)
    return hashes


def _format_modalities(item: dict[str, Any]) -> str:
    inputs = [str(x) for x in _as_list(item.get("input_modalities"))]
    outputs = [str(x) for x in _as_list(item.get("output_modalities"))]
    return f"{'+'.join(inputs) or '?'} -> {'+'.join(outputs) or '?'}"


@models_app.command("search")
def models_search(
    query: Annotated[str, typer.Argument(help="Search query.")],
    limit: Annotated[int, typer.Option("--limit", "-n", help="Maximum results.")] = 20,
    json_output: JsonOption = False,
) -> None:
    """Search the OpenRouter catalog (including non-text models)."""
    result = _run(lambda services: services.catalog.search_models(query, limit), json_output)
    if json_output:
        _emit_json(result)
        return
    items = [_as_dict(item) for item in _as_list(result.get("items"))]
    if not items:
        typer.echo("No models found.")
        return
    rows = [
        [
            str(item.get("id") or ""),
            str(item.get("name") or ""),
            _format_modalities(item),
            _fmt_price(item.get("display_price"), item.get("display_unit")),
        ]
        for item in items
    ]
    _print_table(["Model ID", "Name", "Modalities", "Price"], rows)
    typer.echo(f"\nShowing {len(items)} of {result.get('total', len(items))} models.")


PROVIDER_SORT_OPTIONS = (
    "effective-input",
    "effective-output",
    "list-input",
    "list-output",
    "throughput",
    "latency",
    "uptime",
    "provider",
)


def _provider_sort_value(row: dict[str, Any], sort_key: str) -> float | None:
    effective = _as_dict(row.get("effective"))
    pricing = _as_dict(row.get("pricing"))
    performance = _as_dict(row.get("performance"))
    uptime = _as_dict(row.get("uptime"))
    if sort_key == "effective-input":
        return to_float(effective.get("input"))
    if sort_key == "effective-output":
        return to_float(effective.get("output"))
    if sort_key == "list-input":
        return to_float(pricing.get("input"))
    if sort_key == "list-output":
        return to_float(pricing.get("output"))
    if sort_key == "throughput":
        return to_float(performance.get("throughput"))
    if sort_key == "latency":
        return to_float(performance.get("latency"))
    if sort_key == "uptime":
        return to_float(uptime.get("last_30m"))
    return None


def _sort_providers(providers: list[dict[str, Any]], sort_key: str) -> list[dict[str, Any]]:
    if sort_key not in PROVIDER_SORT_OPTIONS:
        raise ValidationError(
            "invalid_sort",
            "Sort must be one of: " + ", ".join(PROVIDER_SORT_OPTIONS) + ".",
            params={"sort": sort_key},
        )
    if sort_key == "provider":
        return sorted(providers, key=lambda row: str(row.get("provider_name") or "").lower())
    descending = sort_key in {"throughput", "uptime"}

    def key_func(row: dict[str, Any]) -> tuple[int, float, str]:
        value = _provider_sort_value(row, sort_key)
        if value is None:
            return (1, 0.0, str(row.get("provider_name") or "").lower())
        primary = -value if descending else value
        return (0, primary, str(row.get("provider_name") or "").lower())

    return sorted(providers, key=key_func)


@app.command("providers")
def providers_command(
    model_id: Annotated[str, typer.Argument(help="Model ID, e.g. anthropic/claude-fable-5.2.")],
    sort: Annotated[
        str,
        typer.Option("--sort", help="Sort order: " + ", ".join(PROVIDER_SORT_OPTIONS) + "."),
    ] = "effective-input",
    refresh: Annotated[
        bool, typer.Option("--refresh", help="Bypass cached pricing and statistics.")
    ] = False,
    json_output: JsonOption = False,
) -> None:
    """Compare providers for a model using effective and list prices."""
    result = _run(lambda services: services.pricing.analyze(model_id, force=refresh), json_output)
    try:
        providers = _sort_providers(
            [_as_dict(item) for item in _as_list(result.get("providers"))], sort
        )
    except AppError as exc:
        _exit_error(exc, json_output)
    output = dict(result)
    output["providers"] = providers
    if json_output:
        _emit_json(output)
        return

    model = _as_dict(result.get("model"))
    summary = _as_dict(result.get("summary"))
    cheapest_input = _as_dict(summary.get("cheapest_input"))
    cheapest_output = _as_dict(summary.get("cheapest_output"))
    typer.echo(f"{model.get('name') or model_id} ({model.get('id') or model_id})")
    if cheapest_input:
        typer.echo(
            f"Cheapest effective input: {cheapest_input.get('provider_name')} "
            f"({_fmt_price(cheapest_input.get('value'))})"
        )
    if cheapest_output:
        typer.echo(
            f"Cheapest effective output: {cheapest_output.get('provider_name')} "
            f"({_fmt_price(cheapest_output.get('value'))})"
        )
    for raw_warning in _as_list(result.get("warnings")):
        warning = _as_dict(raw_warning)
        typer.echo(f"Warning: {warning.get('message') or warning.get('code')}")
    typer.echo("")

    rows: list[list[str]] = []
    for row in providers:
        effective = _as_dict(row.get("effective"))
        pricing = _as_dict(row.get("pricing"))
        performance = _as_dict(row.get("performance"))
        uptime = _as_dict(row.get("uptime"))
        unit = pricing.get("unit")
        rows.append(
            [
                str(row.get("provider_name") or ""),
                str(row.get("endpoint_tag") or row.get("provider_slug") or ""),
                _fmt_price(effective.get("input"), unit),
                _fmt_price(effective.get("output"), unit),
                _fmt_pct(effective.get("cache_hit_rate")),
                _fmt_price(pricing.get("input"), unit),
                _fmt_price(pricing.get("output"), unit),
                _fmt_throughput(performance.get("throughput")),
                _fmt_latency(performance.get("latency")),
                _fmt_uptime(uptime.get("last_30m")),
            ]
        )
    _print_table(
        [
            "Provider",
            "Endpoint",
            "Eff input",
            "Eff output",
            "Cache",
            "List input",
            "List output",
            "Throughput",
            "Latency",
            "Uptime",
        ],
        rows,
    )


@app.command("credits")
def credits_command(json_output: JsonOption = False) -> None:
    """Show the OpenRouter credit balance."""
    result = _run(lambda services: services.credits.get_credits(), json_output)
    if json_output:
        _emit_json(result)
        return
    typer.echo(f"Balance:       {_fmt_usd(result.get('balance'))}")
    typer.echo(f"Total credits: {_fmt_usd(result.get('total_credits'))}")
    typer.echo(f"Total usage:   {_fmt_usd(result.get('total_usage'))}")


@policies_app.command("list")
def policies_list(json_output: JsonOption = False) -> None:
    """List model & provider policies and available API keys."""
    result = _run(lambda services: services.policies.overview(), json_output)
    if json_output:
        _emit_json(result)
        return
    policies = [_as_dict(policy) for policy in _as_list(result.get("policies"))]
    if not policies:
        typer.echo("No policies found.")
    else:
        rows = []
        for policy in policies:
            providers = ", ".join(
                str(item) for item in _as_list(policy.get("allowed_providers"))
            ) or "—"
            name = str(policy.get("name") or "")
            if policy.get("is_legacy_mapped"):
                name += " [legacy]"
            rows.append(
                [
                    str(policy.get("id") or ""),
                    name,
                    providers,
                    str(len(_as_list(policy.get("api_key_hashes")))),
                ]
            )
        _print_table(["Policy ID", "Name", "Allowed providers", "Keys"], rows)
    for raw_warning in _as_list(result.get("warnings")):
        warning = _as_dict(raw_warning)
        typer.echo(f"Warning: {warning.get('message') or warning.get('code')}")


@policies_app.command("show")
def policies_show(
    target: Annotated[str, typer.Argument(help="Policy id or name.")],
    json_output: JsonOption = False,
) -> None:
    """Show a single policy by id or name."""
    overview = _run(lambda services: services.policies.overview(), json_output)
    policy = _find_policy(overview, target)
    if policy is None:
        _exit_error(
            NotFoundError(
                "policy_not_found",
                f"Policy '{target}' was not found.",
                params={"policy": target},
            ),
            json_output,
        )
    if json_output:
        _emit_json(policy)
        return
    typer.echo(f"ID:        {policy.get('id')}")
    typer.echo(f"Name:      {policy.get('name')}")
    typer.echo(
        "Providers: "
        + (", ".join(str(item) for item in _as_list(policy.get("allowed_providers"))) or "—")
    )
    typer.echo(
        "Keys:      "
        + (", ".join(str(item) for item in _as_list(policy.get("api_key_hashes"))) or "—")
    )
    if policy.get("is_legacy_mapped"):
        typer.echo("Legacy:    yes (will be migrated into a clean policy on apply)")


@policies_app.command("apply")
def policies_apply(
    policy: Annotated[
        str,
        typer.Option("--policy", help="Policy id, name, or 'new:Policy Name'."),
    ],
    providers: Annotated[
        str,
        typer.Option("--providers", help="Comma-separated provider slugs to allow."),
    ],
    keys: Annotated[
        str,
        typer.Option("--keys", help="Comma-separated API key names, labels, or hashes."),
    ],
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Show the planned diff without writing.")
    ] = False,
    yes: Annotated[
        bool, typer.Option("--yes", help="Confirm the mutation (required without --dry-run).")
    ] = False,
    json_output: JsonOption = False,
) -> None:
    """Apply a provider allowlist to an existing or new policy."""
    if not dry_run and not yes:
        _exit_error(
            ValidationError(
                "confirmation_required",
                "Pass --yes to apply changes, or use --dry-run to preview.",
            ),
            json_output,
        )

    provider_list = _split_csv(providers)
    if not provider_list:
        _exit_error(
            ValidationError("allowed_providers_empty", "Select at least one provider."),
            json_output,
        )
    key_targets = _split_csv(keys)
    if not key_targets:
        _exit_error(
            ValidationError(
                "key_hashes_empty",
                "Select at least one API key.",
            ),
            json_output,
        )

    overview = _run(lambda services: services.policies.overview(), json_output)
    policy_target = policy.strip()
    policy_id: str | None = None
    policy_name: str | None = None
    current: dict[str, Any] | None = None
    if policy_target.lower().startswith("new:"):
        policy_name = policy_target[4:].strip()
        if not policy_name:
            _exit_error(
                ValidationError("policy_name_missing", "New policies need a non-empty name."),
                json_output,
            )
    else:
        current = _find_policy(overview, policy_target)
        if current is None:
            _exit_error(
                NotFoundError(
                    "policy_not_found",
                    f"Policy '{policy_target}' was not found.",
                    params={"policy": policy_target},
                ),
                json_output,
            )
        policy_id = str(current.get("id") or "")

    keys_list = [_as_dict(item) for item in _as_list(overview.get("keys"))]
    if not keys_list:
        _exit_error(
            ValidationError(
                "keys_unavailable",
                "No API keys could be loaded. Check your management key permissions.",
            ),
            json_output,
        )
    try:
        key_hashes = _resolve_key_hashes(keys_list, key_targets)
    except AppError as exc:
        _exit_error(exc, json_output)

    current_providers = (
        [str(item) for item in _as_list(current.get("allowed_providers"))] if current else []
    )
    current_hashes = (
        [str(item) for item in _as_list(current.get("api_key_hashes"))] if current else []
    )
    added_providers = sorted(set(provider_list) - set(current_providers))
    removed_providers = sorted(set(current_providers) - set(provider_list))
    added_keys = [item for item in key_hashes if item not in current_hashes]
    removed_keys = [item for item in current_hashes if item not in key_hashes]
    legacy_migration = bool(current.get("is_legacy_mapped")) if current else False
    preview: dict[str, Any] = {
        "dry_run": dry_run,
        "mode": "create" if policy_id is None else "update",
        "policy_id": policy_id,
        "policy_name": policy_name
        or (str(current.get("name") or "") if current else ""),
        "allowed_providers": provider_list,
        "key_hashes": key_hashes,
        "added_providers": added_providers,
        "removed_providers": removed_providers,
        "added_key_hashes": added_keys,
        "removed_key_hashes": removed_keys,
        "legacy_migration": legacy_migration,
    }

    if dry_run:
        if json_output:
            _emit_json(preview)
            return
        typer.echo(
            f"Dry run — would {'create' if policy_id is None else 'update'} policy "
            f"{preview['policy_name'] or '(new)'}"
        )
        typer.echo(f"Allowed providers: {', '.join(provider_list)}")
        if added_providers:
            typer.echo(f"  + {', '.join(added_providers)}")
        if removed_providers:
            typer.echo(f"  - {', '.join(removed_providers)}")
        typer.echo(f"Assigned key hashes: {', '.join(key_hashes)}")
        if added_keys:
            typer.echo(f"  + keys: {', '.join(added_keys)}")
        if removed_keys:
            typer.echo(f"  - keys: {', '.join(removed_keys)}")
        if legacy_migration:
            typer.echo("Legacy guardrail will be replaced by a clean policy.")
        return

    result = _run(
        lambda services: services.policies.apply(
            policy_id=policy_id,
            name=policy_name,
            allowed_providers=provider_list,
            key_hashes=key_hashes,
        ),
        json_output,
    )
    if json_output:
        _emit_json(result)
        return
    returned = _as_dict(result.get("policy"))
    action = "created" if result.get("created") else "updated"
    typer.echo(f"Policy {action}: {returned.get('name')} ({returned.get('id')})")
    if result.get("migrated_from_legacy"):
        typer.echo("Legacy guardrail replaced by a clean policy.")
    typer.echo(
        f"Allowed providers: "
        f"{', '.join(str(item) for item in _as_list(returned.get('allowed_providers')))}"
    )
    typer.echo(f"Assigned keys: {result.get('assigned_count', len(key_hashes))}")


@policies_app.command("delete")
def policies_delete(
    target: Annotated[str, typer.Argument(help="Policy id or name.")],
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Show what would be deleted without writing.")
    ] = False,
    yes: Annotated[
        bool, typer.Option("--yes", help="Confirm the deletion.")
    ] = False,
    json_output: JsonOption = False,
) -> None:
    """Delete a policy (legacy guardrails are removed as well)."""
    if not dry_run and not yes:
        _exit_error(
            ValidationError(
                "confirmation_required",
                "Pass --yes to delete the policy, or use --dry-run to preview.",
            ),
            json_output,
        )
    overview = _run(lambda services: services.policies.overview(), json_output)
    policy = _find_policy(overview, target)
    if policy is None:
        _exit_error(
            NotFoundError(
                "policy_not_found",
                f"Policy '{target}' was not found.",
                params={"policy": target},
            ),
            json_output,
        )
    policy_id = str(policy.get("id") or "")
    if dry_run:
        plan = {
            "dry_run": True,
            "policy_id": policy_id,
            "name": policy.get("name"),
            "legacy_mapping": bool(policy.get("is_legacy_mapped")),
            "legacy_guardrail_ids": _as_list(policy.get("legacy_guardrail_ids")),
        }
        if json_output:
            _emit_json(plan)
            return
        typer.echo(f"Dry run — would delete policy {policy.get('name')} ({policy_id})")
        if plan["legacy_mapping"]:
            typer.echo("This also removes the underlying legacy guardrail.")
        return
    result = _run(lambda services: services.policies.delete(policy_id), json_output)
    if json_output:
        _emit_json(result)
        return
    typer.echo(f"Deleted policy {policy_id}.")


@keys_app.command("list")
def keys_list(json_output: JsonOption = False) -> None:
    """List API keys and their credit limits."""
    keys = _run(lambda services: services.keys.list_keys(), json_output)
    if json_output:
        _emit_json({"keys": keys})
        return
    if not keys:
        typer.echo("No API keys found.")
        return
    rows = []
    for key in keys:
        name = str(key.get("name") or key.get("label") or "—")
        limit = key.get("limit")
        limit_text = "unlimited" if limit is None else _fmt_usd(limit)
        rows.append(
            [
                name,
                str(key.get("hash") or ""),
                limit_text,
                str(key.get("limit_reset") or "none"),
                _fmt_usd(key.get("usage")),
            ]
        )
    _print_table(["Name", "Hash", "Limit", "Reset", "Usage"], rows)


def _parse_limit_option(value: str) -> float | None:
    text = value.strip().lower()
    if text in {"", "none", "null", "unlimited"}:
        return None
    parsed = to_float(text)
    if parsed is None or parsed < 0 or parsed >= 1_000_000 or (0 < parsed < 0.000001):
        raise ValidationError(
            "key_limit_invalid",
            "Limit must be 0, 'none', or between 0.000001 and 999999 USD.",
            params={"limit": value},
        )
    return parsed


def _parse_reset_option(value: str) -> str | None:
    text = value.strip().lower()
    if text in {"", "none", "null"}:
        return None
    if text not in {"daily", "weekly", "monthly"}:
        raise ValidationError(
            "key_reset_invalid",
            "Reset must be daily, weekly, monthly, or none.",
            params={"reset": value},
        )
    return text


def _find_key(keys: list[dict[str, Any]], target: str) -> dict[str, Any] | None:
    needle = target.strip().lower()
    for key in keys:
        if str(key.get("hash") or "") == target.strip():
            return key
        names = {
            str(key.get("name") or "").strip().lower(),
            str(key.get("label") or "").strip().lower(),
        }
        if needle in names:
            return key
    return None


@keys_app.command("set-limit")
def keys_set_limit(
    target: Annotated[str, typer.Argument(help="API key hash, name, or label.")],
    limit: Annotated[
        str, typer.Option("--limit", help="USD limit, 0, or 'none' for unlimited.")
    ],
    reset: Annotated[
        str | None,
        typer.Option("--reset", help="Reset interval: daily, weekly, monthly, or none."),
    ] = None,
    include_byok: Annotated[
        bool | None,
        typer.Option(
            "--include-byok/--exclude-byok",
            help="Whether BYOK usage counts against the key limit.",
        ),
    ] = None,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Show the planned update without writing.")
    ] = False,
    yes: Annotated[
        bool, typer.Option("--yes", help="Confirm the mutation (required without --dry-run).")
    ] = False,
    json_output: JsonOption = False,
) -> None:
    """Set the credit limit and reset interval for an API key."""
    try:
        limit_value = _parse_limit_option(limit)
        reset_value = _parse_reset_option(reset) if reset is not None else None
    except AppError as exc:
        _exit_error(exc, json_output)
    if not dry_run and not yes:
        _exit_error(
            ValidationError(
                "confirmation_required",
                "Pass --yes to update the key, or use --dry-run to preview.",
            ),
            json_output,
        )

    keys = _run(lambda services: services.keys.list_keys(), json_output)
    key = _find_key(keys, target)
    if key is None:
        _exit_error(
            NotFoundError(
                "key_not_found",
                f"API key '{target}' was not found.",
                params={"key": target},
            ),
            json_output,
        )
    key_hash = str(key.get("hash") or "")
    kwargs: dict[str, Any] = {"limit": limit_value}
    update: dict[str, Any] = {"limit": limit_value}
    if reset is not None:
        kwargs["limit_reset"] = reset_value
        update["limit_reset"] = reset_value
    if include_byok is not None:
        kwargs["include_byok_in_limit"] = include_byok
        update["include_byok_in_limit"] = include_byok

    if dry_run:
        plan = {
            "dry_run": True,
            "key": {
                "hash": key_hash,
                "name": key.get("name"),
                "label": key.get("label"),
            },
            "current": {
                "limit": key.get("limit"),
                "limit_reset": key.get("limit_reset"),
                "include_byok_in_limit": key.get("include_byok_in_limit"),
            },
            "update": update,
        }
        if json_output:
            _emit_json(plan)
            return
        typer.echo(
            f"Dry run — would update key {key.get('name') or key_hash} ({key_hash})"
        )
        typer.echo(
            "  limit: "
            + ("unlimited" if limit_value is None else _fmt_usd(limit_value))
        )
        if "limit_reset" in update:
            typer.echo(f"  reset: {update['limit_reset'] or 'none'}")
        if "include_byok_in_limit" in update:
            typer.echo(f"  include BYOK: {update['include_byok_in_limit']}")
        return

    result = _run(
        lambda services: services.keys.update_key_limit(key_hash, **kwargs), json_output
    )
    if json_output:
        _emit_json(result)
        return
    typer.echo(f"Updated key {key_hash}.")
    updated_key = _as_dict(result.get("key"))
    updated_limit = updated_key.get("limit")
    typer.echo(
        "Limit: "
        + ("unlimited" if updated_limit is None else _fmt_usd(updated_limit))
        + f" (reset: {updated_key.get('limit_reset') or 'none'})"
    )


@quickstarts_app.command("list")
def quickstarts_list(json_output: JsonOption = False) -> None:
    """List quickstart models (custom list or shipped defaults)."""
    result = _run(_quickstarts_list_action, json_output)
    if json_output:
        _emit_json(result)
        return
    items = [_as_dict(item) for item in _as_list(result.get("items"))]
    if not items:
        typer.echo("No quickstarts configured.")
        return
    rows = [
        [
            str(item.get("modelId") or ""),
            str(item.get("label") or ""),
        ]
        for item in items
    ]
    _print_table(["Model ID", "Label"], rows)
    typer.echo(
        "Customized: " + ("yes" if result.get("customized") else "no (defaults)")
    )


async def _quickstarts_list_action(services: Services) -> dict[str, Any]:
    return services.quickstarts.list_items()


@quickstarts_app.command("add")
def quickstarts_add(
    model_id: Annotated[str, typer.Argument(help="OpenRouter model ID.")],
    label: Annotated[
        str | None, typer.Option("--label", help="Optional short label for the chip.")
    ] = None,
    json_output: JsonOption = False,
) -> None:
    """Add a model to the quickstarts."""

    async def action(services: Services) -> dict[str, Any]:
        current = services.quickstarts.list_items()
        items = [dict(_as_dict(item)) for item in _as_list(current.get("items"))]
        if any(str(item.get("modelId") or "") == model_id for item in items):
            raise ValidationError(
                "quickstart_exists",
                f"Quickstart '{model_id}' already exists.",
                params={"model_id": model_id},
            )
        items.append({"modelId": model_id, "label": label or model_id})
        return services.quickstarts.set_items(items)

    result = _run(action, json_output)
    if json_output:
        _emit_json(result)
        return
    typer.echo(f"Added quickstart {model_id}.")


@quickstarts_app.command("remove")
def quickstarts_remove(
    model_id: Annotated[str, typer.Argument(help="OpenRouter model ID.")],
    json_output: JsonOption = False,
) -> None:
    """Remove a model from the quickstarts."""

    async def action(services: Services) -> dict[str, Any]:
        current = services.quickstarts.list_items()
        items = [dict(_as_dict(item)) for item in _as_list(current.get("items"))]
        remaining = [item for item in items if str(item.get("modelId") or "") != model_id]
        if len(remaining) == len(items):
            raise NotFoundError(
                "quickstart_not_found",
                f"Quickstart '{model_id}' was not found.",
                params={"model_id": model_id},
            )
        return services.quickstarts.set_items(remaining)

    result = _run(action, json_output)
    if json_output:
        _emit_json(result)
        return
    typer.echo(f"Removed quickstart {model_id}.")


@quickstarts_app.command("reset")
def quickstarts_reset(json_output: JsonOption = False) -> None:
    """Reset quickstarts to the shipped defaults."""

    async def action(services: Services) -> dict[str, Any]:
        return services.quickstarts.reset()

    result = _run(action, json_output)
    if json_output:
        _emit_json(result)
        return
    typer.echo("Quickstarts reset to defaults.")


@auth_app.command("status")
def auth_status(json_output: JsonOption = False) -> None:
    """Show whether a management key is configured and where it is stored."""
    status = secrets.get_management_key_status()
    if json_output:
        _emit_json(status)
        return
    typer.echo(f"Configured: {'yes' if status['configured'] else 'no'}")
    typer.echo(f"Storage:    {status['storage'] or 'none'}")
    if status["masked"]:
        typer.echo(f"Key:        {status['masked']}")


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        app()
        return 0
    app(args=argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
