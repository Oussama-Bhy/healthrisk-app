from django.core.management.base import BaseCommand, CommandError

from apps.objectives.obj01_screening import training


class Command(BaseCommand):
    help = ("Objective 1: compare LR / RF / boosting / stacking (5-fold CV, seed 42, 6 metrics, recall target 80%), "
            "write results/*.csv and save apps/ml_engine/artifacts/screening_<kind>.joblib. "
            "Use --kind heart (Framingham) or --kind diabetes (CDC).")

    def add_arguments(self, parser):
        parser.add_argument("--kind", choices=["heart", "diabetes", "both"], default="both")
        parser.add_argument("--csv", default=None, help="Path to the CSV (default: data/framingham.csv or the CDC file in data/)")
        parser.add_argument("--folds", type=int, default=5)
        parser.add_argument("--max-rows", type=int, default=60000, help="Subsample the CDC file (default 60000; 0 = all rows)")

    def handle(self, *args, **opts):
        kinds = ["heart", "diabetes"] if opts["kind"] == "both" else [opts["kind"]]
        for kind in kinds:
            self.stdout.write(self.style.MIGRATE_HEADING(f"== {kind} =="))
            try:
                out = training.run_training(kind, opts["csv"] if opts["kind"] != "both" else None, n_splits=opts["folds"],
                                            max_rows=opts["max_rows"] or None)
            except (FileNotFoundError, ValueError) as exc:
                raise CommandError(str(exc))
            self.stdout.write(self.style.SUCCESS(f"Deployed: {out['summary']['deployed']}  ->  {out['artifact']}"))
