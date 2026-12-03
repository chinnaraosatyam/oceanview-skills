---
name: oceanview-repo-rules
description: >
  Compact digest of the oceanview_amazonconnect coding rules (.github/instructions) and delivery workflows (.github/agents). Load instead of reading all instruction files; open a full file only when you edit a matching path and need an exact detail.
---

## appconfig — applyTo: lambdas/packages/*/src/**/*.py
- AppConfig FeatureFlags reach the Lambda as flat `{key: {"enabled": bool}}`; use `configuration.get(feature_key)` then `.get("enabled", False)`.
- MUST NOT use `values`/`flags` keys in Lambda parsing (Terraform-only doc). Do not flag `configuration.get(feature_key)` as wrong.

## cleancode — applyTo: **/*.py
- Small single-purpose functions, guard clauses, no magic numbers, group many params into a Pydantic model, no pass-through wrappers, no duplication.
- Raise meaningful exceptions (never return None to hide failure); catch exact exceptions only; validate at service boundary.
- MUST NOT write TODO/FIXME or AI work-log comments; PEP 257 docstrings for public API.

## dynamodb-accessor — applyTo: **/*.py
- All DynamoDB access via a domain/table-specific accessor class; accessor accepts injected `dynamodb_resource`, defaults to `get_dynamodb_resource()` from `common_aws.clients`.
- Accessor owns table names/keys/item mapping; returns Pydantic models (`model_validate(item)`).
- MUST NOT create resources/tables or call `get_item`/`put_item`/`delete_item` outside an accessor.

## general-python — applyTo: **/*.py
- Python 3.14: MUST NOT add `from __future__ import annotations` (remove when editing unless a comment justifies it).
- No redundant coercion of typed values; coerce only at boundary parsing.

## lambda-handler — applyTo: lambdas/packages/*/src/**/*.py
- Reuse before creating: check `common_model`, `common_core` (`type_helper.py`, `helper.py`, `arn.py`, `env.py`), `common_aws` (`clients.py`), `common_api`, `common_metrics`, `common_splunk`.
- Handler: `@event_parser(model=..., envelope=...)`; else `event: dict[str, Any]` allowed only for `lambda_handler`, validated immediately with `Model.model_validate(event)`.
- No bare `dict`/`list`/`set` annotations; BaseModel/TypedDict (`dict[str, str]` only for dynamic keys). `Any` only with comment.
- Return type matches invoking service (TypedDict return -> `.model_dump()`).

## lambda-logging — applyTo: lambdas/packages/*/src/**/*.py
- MUST use Powertools `Logger` at module level (`Logger(service="...")`) and `@logger.inject_lambda_context` on handler. MUST NOT use `print()`.
- MUST NOT use `logger.info()`; use `debug`/`warning`/`error`/`exception`/`critical`.
- MUST mask PII (customer/agent) before logging: `DataMasking().erase(data, fields=[...])` from `aws_lambda_powertools.utilities.data_masking`. Never log credentials/tokens.

## lambda-metrics — applyTo: lambdas/packages/*/src/**/*.py
Metric names PascalCase `<WhatMeasured><Outcome>` (`LookupSuccessful`), never `Status`/`Count`.
- API Gateway lambdas: `@oceanview_api_handler(endpoint="PascalCase", model=Req)` from `common_api.handler_wrapper` (emits `HttpRequests`/`FailedHttpRequests` to `ConnectHub_APIs`; handles validation/errors).
- External HTTP calls: `OceanViewMetrics.log_http_request(lambda: requests.post(...), endpoint="PascalCase", owner="ConnectHub"|"Flagship")` from `common_metrics.metrics`.
- Custom metrics (namespace `ConnectHub_Invoke`): `OceanViewMetrics.add_metric(name=..., unit=MetricUnit.Count, value=1)`; MUST NOT use `single_metric` directly; no dimensions; emit on success and error paths.

## lambda-return — applyTo: lambdas/packages/*/src/**/*.py
- Connect: success returns `dict[str, str]`-compatible (no meaningless `status`); error MUST raise (suppressing needs comment).
- EventBridge / SNS / S3: return None; raise to get retry/DLQ.
- API Gateway proxy: return `{statusCode, body: json.dumps(..), headers}`; on error return 4xx/5xx, do NOT raise.
- SQS / Kinesis / DynamoDB Streams: return `{"batchItemFailures": [{"itemIdentifier": id}]}` (empty if all ok); do not raise unless whole batch should fail.

## lambda-settings — applyTo: terraform/resources/lambda.tf, terraform/resources/services/lambdas/**/*.tf
- `ov_lambda_function` defaults (v1.14.0): timeout 30s, memory 512; override explicitly, don't rely on defaults.
- memory MUST be >= 512 MB; Connect-associated lambdas timeout MUST be <= 8 s.

## lambda-testing — applyTo: lambdas/packages/*/tests/**/*.py
- Fixtures in `conftest.py` (`autouse=True` for env). Tests are methods of exactly one `Test<Feature>` class per file.
- Env vars: `patch.dict(os.environ, {...})` only; MUST NOT mock `get_str_env`/`get_int_env` or assign `os.environ[...]`.
- MUST NOT use `warnings.filterwarnings()`/`import warnings` (root `pytest.toml` suppresses).

## lambda-workspace-entry — applyTo: lambdas/packages/*/pyproject.toml, Taskfile.yaml/.yml
- Each `lambdas/packages/<name>` MUST have one `{"path": "lambdas/packages/<name>"}` in `oceanview_amazonconnect.code-workspace`; flag missing/stale.
- Order: `cdc`; `common_*` A-Z; other lambda packages A-Z; `service_*` A-Z; tool folders; root `"path": "."` last.

## poetry — applyTo: **/*.toml
- Section order: `[project]`, `[tool.poetry.scripts]`, `[tool.poetry]`, `[tool.poetry.dependencies]`, `[tool.poetry.group.dev]` (`optional = true`) + `.dependencies`, `[build-system]` last (`poetry-core>=2.0.0,<3.0.0`, `poetry.core.masonry.api`).
- `[project]` needs name, version, description, authors, readme, `requires-python` (`~=X.Y.Z`); `[tool.poetry] packages = [{include = "pkg", from = "src"}]`.
- `[tool.poetry.scripts]` only in `tools/*`, never lambda packages.
- MUST NOT use `[project.scripts]`, `[project.dependencies]`, `[dependency-groups]`, `[tool.ruff*]` (use `ruff.toml`), `[tool.pytest*]`, `[tool.ty*]`.

## pydantic — applyTo: lambdas/packages/*/src/**/*.py
- Order: (1) built-in constraints via `Annotated[...]`; (2) `common_core/type_helper.py`: `NonEmptyStr`, `NonEmptyStrOrNone`, `BytesField`; (3) inline `Annotated` if single-use, named alias only if reused/domain meaning (reusable across packages -> add to `type_helper.py`); (4) `@field_validator` last resort (cross-field/multi-step), never for trim/length. Use `BeforeValidator` for input transformation.

## requests-parsing — applyTo: lambdas/packages/*/src/**/*.py
- Parse HTTP responses with `Model.model_validate_json(response.text)`; MUST NOT use `Model(**response.json())`.

## terraform-oceanview-provider — applyTo: terraform/**/*.tf
- Any module dir with `oceanview_*` resources MUST have `provider.tf` with `required_providers { oceanview = { source = "registry.terraform.io/local/oceanview" } }`; NO `version` there (root `terraform/resources/provider.tf` pins `~> 1.0`).

## unreachable-code — applyTo: **/src/**/*.py, **/tests/**/*.py
- Unreachable code = wrong type or dead code; fix the cause. MUST NOT use `# type: ignore`, `cast(...)`, or widen to `Any`.
- Wrong type -> fix annotation; dead -> delete (and its tests). Defensive checks only at true boundaries. Exhaustive match: `assert_never`.

## Workflows
Common: no file edits before user Confirms a summary (Goal/Success Criteria/Out of Scope); echo parsed command first; ticket IDs -> `https://otto-eg.atlassian.net/browse/<ID>`; fix and rerun failing checks.
- **New Lambda** (`create-lambda <snake_name> "<purpose>" <API|Flow|Event> [event-source]`; API=api, Flow=connect, Event=event needs source):
  - Touch: `lambdas/packages/<name>/` (`pyproject.toml`, `Taskfile.yaml`, `README.md`, `src/<name>/{__init__,lambda_function,models}.py`, `tests/{__init__,conftest,test_lambda_function}.py`); `terraform/resources/lambdas/<name>/{main,variables,outputs}.tf`; aggregation file (`terraform/resources/lambda_{connect,api,events,infra}.tf`); workspace entry.
  - Rules: runtime `python3.14`, memory >=512, connect timeout <=8; Powertools `Logger`+`Tracer` (`@tracer.capture_lambda_handler`).
  - After: write `docs/reports/lambda-implementation-<name>-<YYYY-MM-DD-HHMMSS>.html` and `docs/architecture/<name>-architecture-<ts>.drawio`.
  - Validate: `task --taskfile lambdas/packages/<name>/Taskfile.yaml format`; `terraform -chdir=terraform/resources fmt -check -recursive`; then `lint`, `type-check`, `test` (same Taskfile).
- **Update Lambda** (`update-lambda <name> "<change>"`):
  - Touch only needed files in `lambdas/packages/<name>/` (src, tests; others only if required); keep public API, logging keys, metrics; add tests per behavior change.
  - Validate: Taskfile `format`, `lint`, `type-check`, `test`; terraform fmt if Terraform changed.
- **New shared service** (`create-service <service_name> "<purpose>"`; libraries only, no `lambda_function.py`, no Terraform):
  - Touch: `lambdas/packages/service_<name>/` (`pyproject.toml`, `Taskfile.yaml` with format/lint/type-check/test/security, `README.md`, `src/service_<name>/{__init__.py with __all__, <module>.py}`, `tests/test_<module>.py`) + workspace entry (alphabetical in `service_*` group).
  - Rules: `requires-python = "~=3.14.0"`; `Logger(child=True)`; inject clients; `str | None` not `Optional`; unittest.mock tests (happy+error per public method). Deps: `common = {path = "../common", develop = true}`; dev: ruff, pytest, pytest-cov, pytest-github-actions-annotate-failures, bandit, ty, boto3, types-boto3.
  - External HTTP API: mirror `service_kusy` (`<name>_api_client.py`, `models.py` on `FromCamelCaseModel`, `requests`, `@tracer.capture_method`; client takes `service_url`, `token`, `timeout_seconds`, never reads env).
  - After: `docs/reports/service-implementation-<name>-<ts>.html`; consumers add `service_<name> = {path = "../service_<name>", develop = true}`.
  - Validate: Taskfile `format`, `lint`, `type-check`, `test`, `security` (`task --taskfile lambdas/packages/service_<name>/Taskfile.yaml <task>`).
- **Check** (`[package]`; resolve: arg, active editor path, then `pwd`, under `lambdas/packages/<pkg>/`; else ask): run `pwd` first; fix only that package's `src`/`tests` (max 3 tries per check; no pyproject/Terraform edits).
  - `task -t <repo>/lambdas/packages/<pkg>/Taskfile.yaml lint`, then `type-check`, then `test`; if `terraform/resources/lambdas/<pkg>/` exists: `terraform fmt -check terraform/resources/lambdas/<pkg>` (verify only).
- **Code review** (`code-review [1|2|3] [branch]`, default level 3): no code changes; branch mode: fetch, base `origin/develop`>`origin/main`>`origin/master`, diff `<base>...origin/<branch>`; no branch: current `lambdas/packages/<name>/` + `terraform/resources/lambdas/<name>/` + aggregation tf + workspace file (local diff).
  - Output: findings table (RED/YELLOW/GREEN, file, line, fix), security table, improvements P1-P3; security review mandatory.
  - Always write `docs/reports/code-review-<scope>-<YYYY-MM-DD-HHMMSS>.html`, give `Preview: [Open HTML report](docs/reports/<file>.html)`, open it. Empty result: `No findings.`

## When to open the full file
Open `REPO/.github/instructions/<file>` only when editing a matching path and the digest lacks the exact detail:
- `lambda-handler`, `lambda-logging`, `lambda-metrics`, `lambda-return`, `unreachable-code`, `poetry`, `pydantic`, `cleancode`, and any other topic above, each as `REPO/.github/instructions/<name>.instructions.md`
- Agent specs: `REPO/.github/agents/<name>.agent.md`.
