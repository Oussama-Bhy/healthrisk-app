"""Fetch the datasets that can be downloaded without a login.

    python manage.py download_data            # all
    python manage.py download_data --disease diabetes
"""
import urllib.request

from django.core.management.base import BaseCommand

from apps.ml_engine.datasets import DATASETS, dataset_path


class Command(BaseCommand):
    help = "Download the article datasets that are publicly downloadable into data/"

    def add_arguments(self, parser):
        parser.add_argument("--disease", choices=list(DATASETS))

    def handle(self, *args, **opts):
        for disease in ([opts["disease"]] if opts["disease"] else DATASETS):
            cfg = DATASETS[disease]
            path = dataset_path(disease)
            if path.exists():
                self.stdout.write(f"[{disease}] already there: {path.name}")
                continue
            if not cfg["download_url"]:
                self.stdout.write(self.style.WARNING(
                    f"[{disease}] {cfg['article_id']} cannot be downloaded automatically.\n"
                    f"    Save it as data/{cfg['filename']}\n    {cfg['manual']}"))
                continue
            path.parent.mkdir(exist_ok=True)
            urllib.request.urlretrieve(cfg["download_url"], path)
            self.stdout.write(self.style.SUCCESS(f"[{disease}] {cfg['article_id']} saved to {path}"))
