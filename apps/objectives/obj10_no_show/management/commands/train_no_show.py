from django.core.management.base import BaseCommand, CommandError

from apps.objectives.obj10_no_show import training


class Command(BaseCommand):
    help = ("Objective 10: compare ensembles on the Kaggle no-show dataset (grouped 5-fold CV, seed 42, 6 metrics), "
            "write results/comparison.csv and save the best model to apps/ml_engine/artifacts/no_show.joblib.")

    def add_arguments(self, parser):
        parser.add_argument("--csv", default=None, help="Path to the CSV (default: data/NS_no_show_appointments.csv)")
        parser.add_argument("--folds", type=int, default=5)

    def handle(self, *args, **opts):
        try:
            out = training.run_training(opts["csv"], n_splits=opts["folds"])
        except FileNotFoundError as exc:
            raise CommandError(str(exc))
        self.stdout.write(self.style.SUCCESS(f"Best model: {out['best']}"))
        self.stdout.write(f"Artifact: {out['artifact']}")
