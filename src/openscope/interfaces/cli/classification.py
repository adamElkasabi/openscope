"""Classification commands; calculation and format policies retain their native owners."""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import UTC, datetime

from openscope.classify.application.classify_ledger import (
    PipelineConfig,
    classify_ledger,
    summarise,
)
from openscope.classify.domain.evaluation import evaluate
from openscope.classify.domain.review import apply_review, to_activities
from openscope.classify.domain.rules import RuleSet
from openscope.factors.domain.models import EmissionFactor
from openscope.factors.domain.registry import FactorRegistry
from openscope.infrastructure.ai.anthropic import LLMClassifier
from openscope.infrastructure.datasets.classification_rules import load_default_rules
from openscope.infrastructure.files.classification_evaluation import read_labels
from openscope.infrastructure.files.classification_ledger import read_ledger
from openscope.infrastructure.files.classification_memory import (
    load_supplier_memory,
    save_supplier_memory,
)
from openscope.infrastructure.files.classification_review import (
    append_audit_log,
    read_review_csv,
    write_review_csv,
)
from openscope.infrastructure.files.classification_rules import load_rule_csv
from openscope.infrastructure.serialization.json_output import dumps_json
from openscope.interfaces.cli.catalog import _registry


def _spend_factors(reg: FactorRegistry) -> list[EmissionFactor]:
    from openscope.shared import units

    return [f for f in reg if units.get_unit(f.activity_unit).dimension.startswith("currency:")]


def cmd_classify(args: argparse.Namespace) -> int:
    """Run the existing cmd classify boundary with explicit native dependencies."""
    reg = _registry(args.factors, args.no_bundled, args.dataset)
    lines = read_ledger(args.ledger, default_currency=args.currency)
    rules = RuleSet() if args.no_default_rules else load_default_rules()
    for path in args.rules or []:
        rules = rules + load_rule_csv(path)
    memory = load_supplier_memory(args.memory) if args.memory else None
    llm = None
    if args.llm:
        llm = LLMClassifier.from_env(
            _spend_factors(reg), model=args.model, effort=args.effort, batch_size=args.batch_size
        )
    classified = classify_ledger(
        lines, rules, memory, llm, PipelineConfig(threshold=args.threshold)
    )
    write_review_csv(classified, args.out)

    s = summarise(classified)
    print(f"Classified {s['lines']} ledger lines -> {args.out}")
    print(f"  by status: {s['by_status']}")
    print(f"  by source: {s['by_source']}")
    print(f"  spend share needing review: {s['spend_share_needing_review']:.1%}")
    if llm is not None:
        u = llm.usage
        print(
            f"  model {llm.model}: {u.requests} requests, {u.input_tokens:,} input "
            f"(+{u.cache_read_input_tokens:,} cached) / {u.output_tokens:,} output tokens"
        )
        for f in u.failed_batches:
            print(f"  ! batch left for review: {f}", file=sys.stderr)
    if args.labels:
        report = evaluate(classified, read_labels(args.labels))
        print(dumps_json(report.as_dict()))
    return 0


def cmd_review_apply(args: argparse.Namespace) -> int:
    """Run the existing cmd review apply boundary with explicit native dependencies."""
    from openscope.infrastructure.files.activities import ACTIVITY_COLUMNS

    reg = _registry(args.factors, args.no_bundled, args.dataset)
    memory = load_supplier_memory(args.memory) if args.memory else None
    outcome = apply_review(
        read_review_csv(args.review),
        args.reviewer,
        known_factor_ids={f.factor_id for f in reg},
        memory=memory,
        now=datetime.now(UTC),
    )
    if args.audit_log:
        append_audit_log(outcome.audit_entries, args.audit_log)
    if memory is not None and args.memory:
        save_supplier_memory(memory, args.memory)
    acts = to_activities(outcome.lines)
    with open(args.activities_out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=ACTIVITY_COLUMNS, lineterminator="\n")
        w.writeheader()
        for a in acts:
            row = a.model_dump(mode="json")
            w.writerow({k: "" if row.get(k) is None else row[k] for k in ACTIVITY_COLUMNS})
    print(f"Applied {len(outcome.audit_entries)} review decisions by {args.reviewer}")
    print(f"Wrote {len(acts)} spend-based activities to {args.activities_out}")
    if outcome.still_pending:
        print(f"  {len(outcome.still_pending)} lines still need review (not exported)")
    return 0
