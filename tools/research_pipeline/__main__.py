from __future__ import annotations

import argparse
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from .pipeline import ResearchPipeline, configured_seed_urls, select_products


def _repository_root() -> Path:
    return Path(__file__).resolve().parents[2]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tools.research_pipeline",
        description="Discover food-safety sources into an isolated human-review bundle.",
    )
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--product", help="Canonical product ID, such as TF-P001.")
    scope.add_argument("--batch", type=int, choices=range(1, 6))
    scope.add_argument("--all", action="store_true", dest="all_products")
    parser.add_argument("--resume", metavar="RUN_ID")
    parser.add_argument("--run-id")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--max-results", type=int, default=5)
    parser.add_argument("--max-documents-per-product", type=int, default=2)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--cache-dir", type=Path)
    parser.add_argument("--bing-key", help="Overrides TALK4FOOD_BING_SEARCH_KEY.")
    parser.add_argument("--log-level", default="INFO")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.max_results < 1 or args.max_documents_per_product < 0:
        parser.error("result limits must be positive and document limit non-negative.")
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    root = _repository_root()
    catalogue_path = root / "docs" / "research" / "PRODUCT-CATALOGUE.md"
    try:
        products = select_products(
            catalogue_path,
            product_id=args.product,
            batch_number=args.batch,
            all_products=args.all_products,
        )
        run_id = args.resume or args.run_id or datetime.now(
            timezone.utc
        ).strftime("run-%Y%m%dT%H%M%SZ")
        output_dir = args.output_dir or root / "docs" / "research" / ".pipeline" / "runs"
        cache_dir = args.cache_dir or (
            Path.home() / ".cache" / "talk4food" / "research-pipeline"
        )
        pipeline = ResearchPipeline(
            catalogue_path=catalogue_path,
            output_root=output_dir,
            cache_path=cache_dir / "documents.sqlite3",
            max_results=args.max_results,
            max_documents_per_product=args.max_documents_per_product,
            refresh=args.refresh,
            bing_api_key=args.bing_key or os.getenv("TALK4FOOD_BING_SEARCH_KEY"),
            seed_urls=configured_seed_urls(),
        )
        run_root = pipeline.run(
            products,
            run_id=run_id,
            resume=bool(args.resume),
        )
    except (OSError, ValueError, RuntimeError, FileExistsError) as exc:
        logging.getLogger("talk4food.research_pipeline").error("%s", exc)
        return 2
    print(f"Review bundle: {run_root}")
    print(f"Execution report: {run_root / 'execution-report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
