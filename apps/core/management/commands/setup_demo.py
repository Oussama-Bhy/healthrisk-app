"""Prepare a machine for a demo of the team's objectives (1, 3, 4, 9 and 10) in one command.

    python manage.py setup_demo                 # download what can be, train what is missing, create demo accounts
    python manage.py setup_demo --skip-train    # accounts only, and a report of what is missing
    python manage.py setup_demo --retrain       # train everything again

What it does NOT do: download datasets that need a login (D1 heart, Kaggle no-show, CDC, Framingham). It tells you
which file is missing and where to put it. CSV files and trained models are git-ignored; nothing here commits anything.
Demo accounts are for a local machine only: the command refuses to run with DEBUG off unless --force is given.
"""
import secrets
from datetime import date, timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.ml_engine.datasets import DATASETS
from apps.objectives.obj01_screening import data as screening_data
from apps.objectives.obj01_screening import modeling as screening_modeling
from apps.objectives.obj10_no_show import modeling as no_show_modeling
from apps.objectives.obj10_no_show.models import Appointment
from apps.objectives.obj10_no_show.service import age_on, score_booking
from apps.patients.models import Patient
from django.utils import timezone

DATA_DIR = Path(settings.BASE_DIR) / "data"
DOCTOR_USERNAME = "docteur_demo"
PATIENT_USERNAME = "patient_demo"
SECRETARY_USERNAME = "secretaire_demo"


def _baseline_job(disease, label, used_by, manual_hint=None):
    cfg = DATASETS[disease]
    return {
        "label": label, "used_by": used_by,
        "files": [[cfg["filename"]]], "download": disease if cfg["download_url"] else None,
        "hint": manual_hint or f"Enregistrez le fichier sous data/{cfg['filename']}.",
        "artifact": lambda d=disease: Path(settings.ML_ARTIFACTS_DIR) / f"{d}.joblib",
        "command": ("train_baseline", ["--disease", disease]),
    }


def build_jobs():
    return [
        _baseline_job("diabetes", "Moteur partagé : diabète (D9)", "objectifs 4 et 9"),
        _baseline_job("diabetes_symptoms", "Auto-évaluation : symptômes (D8)", "objectif 3"),
        _baseline_job("heart", "Moteur partagé : cœur (D1)", "objectif 9",
                      "Fichier heart_statlog_cleveland_hungary_final.csv (IEEE DataPort ou Kaggle « Heart Disease Dataset "
                      "(Comprehensive) »), à enregistrer sous data/D1_heart_comprehensive.csv."),
        {"label": "Dépistage : cœur (Framingham)", "used_by": "objectif 1",
         "files": [screening_data.FRAMINGHAM_FILES], "download": None,
         "hint": "Fichier framingham.csv à placer dans data/.",
         "artifact": lambda: screening_modeling.artifact_path("heart"),
         "command": ("train_screening", ["--kind", "heart"])},
        {"label": "Dépistage : diabète (CDC)", "used_by": "objectif 1",
         "files": [screening_data.CDC_FILES], "download": None,
         "hint": "Fichier diabetes_binary_health_indicators_BRFSS2015.csv (UCI id 891, version complète) à placer dans data/.",
         "artifact": lambda: screening_modeling.artifact_path("diabetes"),
         "command": ("train_screening", ["--kind", "diabetes"])},
        {"label": "Rendez-vous manqués (Kaggle)", "used_by": "objectif 10",
         "files": [["NS_no_show_appointments.csv"]], "download": None,
         "hint": "Fichier Kaggle « Medical Appointment No Shows » à enregistrer sous data/NS_no_show_appointments.csv.",
         "artifact": lambda: no_show_modeling.artifact_path(),
         "command": ("train_no_show", [])},
    ]


def missing_files(job):
    """Return the list of requirements (each a list of accepted file names) with no file in data/."""
    return [alternatives for alternatives in job["files"] if not any((DATA_DIR / n).exists() for n in alternatives)]


class Command(BaseCommand):
    help = "Download what can be downloaded, train the missing models and create a demo doctor and patient."

    def add_arguments(self, parser):
        parser.add_argument("--skip-download", action="store_true", help="Do not try to download any dataset.")
        parser.add_argument("--skip-train", action="store_true", help="Do not train; only report what is missing.")
        parser.add_argument("--skip-accounts", action="store_true", help="Do not create the demo accounts.")
        parser.add_argument("--retrain", action="store_true", help="Train again even if a model already exists.")
        parser.add_argument("--password", default=None, help="Password for NEW demo accounts (default: random, printed once).")
        parser.add_argument("--reset-passwords", action="store_true", help="Also reset the password of existing demo accounts.")
        parser.add_argument("--force", action="store_true", help="Run even when DEBUG is off (never do this on a real server).")

    def handle(self, *args, **opts):
        if not settings.DEBUG and not opts["force"]:
            raise CommandError("setup_demo creates demo accounts and is meant for a local machine (DEBUG is off). "
                               "Use --force only if you really mean it.")
        report = [self._run_job(job, opts) for job in build_jobs()]
        credentials = None if opts["skip_accounts"] else self._accounts(opts)
        self._summary(report, credentials)

    # ------------------------------------------------------------------ models
    def _run_job(self, job, opts):
        name = job["label"]
        if job["artifact"]().exists() and not opts["retrain"]:
            return (name, job["used_by"], "ok", "modèle déjà entraîné")
        if missing_files(job) and job["download"] and not opts["skip_download"]:
            try:
                call_command("download_data", "--disease", job["download"], stdout=self.stdout)
            except Exception as exc:   # network errors, bad URL...
                self.stdout.write(self.style.WARNING(f"Téléchargement impossible ({exc})."))
        gaps = missing_files(job)
        if gaps:
            return (name, job["used_by"], "missing", job["hint"])
        if opts["skip_train"]:
            return (name, job["used_by"], "ready", "données présentes, entraînement non lancé (--skip-train)")
        command, args = job["command"]
        self.stdout.write(self.style.MIGRATE_HEADING(f"Entraînement : {name}"))
        try:
            call_command(command, *args, stdout=self.stdout)
        except (CommandError, FileNotFoundError, ValueError, OSError) as exc:
            return (name, job["used_by"], "failed", str(exc))
        return (name, job["used_by"], "ok", "modèle entraîné")

    # ---------------------------------------------------------------- accounts
    def _accounts(self, opts):
        User = get_user_model()
        shown = {}
        password = opts["password"] or secrets.token_urlsafe(9)
        notes = []
        users = {}
        for username, role, first, last in ((DOCTOR_USERNAME, "doctor", "Démo", "Médecin"), (PATIENT_USERNAME, "patient", "Démo", "Patient"),
                                            (SECRETARY_USERNAME, "secretary", "Démo", "Secrétaire")):
            user, created = User.objects.get_or_create(username=username, defaults={"role": role, "first_name": first, "last_name": last})
            if created or opts["reset_passwords"]:
                user.set_password(password)
                user.save()
                shown[username] = password
            else:
                notes.append(f"{username} existe déjà : mot de passe inchangé.")
            if user.role != role:
                notes.append(f"ATTENTION : {username} a le rôle « {user.role} » au lieu de « {role} » (non modifié).")
            users[username] = user
        patient, _ = Patient.objects.get_or_create(user=users[PATIENT_USERNAME])
        if not patient.date_of_birth:
            patient.date_of_birth = date(1974, 6, 15)
        if not patient.sex:
            patient.sex = Patient.Sex.FEMALE
        patient.save()
        patient.doctors.add(users[DOCTOR_USERNAME])
        seeded = self._seed_appointments(users[DOCTOR_USERNAME], patient)
        if seeded:
            notes.append(f"{seeded} rendez-vous de démonstration créés (historique de {PATIENT_USERNAME} et agenda du médecin).")
        return {"passwords": shown, "notes": notes}

    # ------------------------------------------------------------ appointments
    def _seed_appointments(self, doctor, demo_patient):
        """Give the demo clinic an agenda: a history for patient_demo (so the no-show model reads a real history from the
        database) and three other patients with different risks. Runs once: nothing is added if patient_demo already
        has appointments. The extra patients have no usable password (they cannot log in)."""
        if demo_patient.appointments.exists():
            return 0
        User = get_user_model()
        today = timezone.localdate()

        def workday(offset):
            day = today + timedelta(days=offset)
            return day + timedelta(days=1) if day.weekday() == 6 else day

        S = Appointment.Status
        plan = [
            # (patient, date of birth, [(offset in days, status)], upcoming offset)
            (demo_patient, None, [(-75, S.ATTENDED), (-50, S.ATTENDED), (-30, S.MISSED), (-12, S.ATTENDED)], 9),
        ]
        extras = [("amina_demo", "Amina", "B.", date(2001, 3, 9), [(-40, S.MISSED), (-20, S.MISSED), (-9, S.ATTENDED)], 24),
                  ("karim_demo", "Karim", "T.", date(1952, 11, 2), [], 2),
                  ("sonia_demo", "Sonia", "M.", date(1989, 7, 21), [(-60, S.ATTENDED), (-33, S.ATTENDED)], 13)]
        for username, first, last, dob, past, upcoming in extras:
            user, created = User.objects.get_or_create(username=username, defaults={"role": "patient", "first_name": first, "last_name": last})
            if created:
                user.set_unusable_password()
                user.save()
            patient, _ = Patient.objects.get_or_create(user=user)
            patient.date_of_birth = patient.date_of_birth or dob
            patient.save()
            patient.doctors.add(doctor)
            plan.append((patient, dob, past, upcoming))
        created_count = 0
        for patient, _dob, past, upcoming in plan:
            for offset, status in past:
                Appointment.objects.create(patient=patient, doctor=doctor, appointment_date=workday(offset), status=status,
                                           booked_at=timezone.now() + timedelta(days=offset - 7))
                created_count += 1
            day = workday(upcoming)
            scored = score_booking(patient, day, age_on(patient.date_of_birth, today))
            result = scored["result"]
            Appointment.objects.create(
                patient=patient, doctor=doctor, appointment_date=day, inputs=scored["row"], model_name=scored["model_name"],
                risk_score=result["score"] if result else None, risk_level=result["level"] if result else "",
                factors=result["factors"] if result else [])
            created_count += 1
        return created_count

    # ----------------------------------------------------------------- summary
    def _summary(self, report, credentials):
        icons = {"ok": "OK       ", "ready": "PRÊT     ", "missing": "MANQUANT ", "failed": "ÉCHEC    "}
        self.stdout.write("\n" + self.style.MIGRATE_HEADING("Modèles"))
        for name, used_by, status, detail in report:
            line = f"  {icons[status]}{name} ({used_by}) : {detail}"
            style = {"ok": self.style.SUCCESS, "ready": self.style.SUCCESS, "missing": self.style.WARNING, "failed": self.style.ERROR}[status]
            self.stdout.write(style(line))
        if credentials is not None:
            self.stdout.write("\n" + self.style.MIGRATE_HEADING("Comptes de démonstration"))
            for username, pwd in credentials["passwords"].items():
                self.stdout.write(f"  {username} / {pwd}")
            for note in credentials["notes"]:
                self.stdout.write(self.style.WARNING(f"  {note}"))
            self.stdout.write(f"  {PATIENT_USERNAME} est suivi par {DOCTOR_USERNAME}. {SECRETARY_USERNAME} voit l'agenda de toute la clinique.")
        self.stdout.write("\n" + self.style.MIGRATE_HEADING("Pistes de démonstration (python manage.py runserver)"))
        for line in (
            "Objectif 1 : /objectives/screening/ (compte médecin)",
            "Objectif 3 : /objectives/self-assessment/ (public)",
            "Objectif 4 : /objectives/remote-monitoring/ (patient : deux mesures, la 2e plus haute ; médecin : l'alerte)",
            "Objectif 9 : /objectives/followup/ (compte médecin)",
            "Objectif 10 : /objectives/no-show/ (simulateur) ; rendez-vous : /objectives/no-show/book/ (patient), /objectives/no-show/agenda/ (médecin, secrétaire)",
            "Parcours complet : /espace/ (page d'accueil différente pour le patient, le médecin et la secrétaire)",
        ):
            self.stdout.write(f"  {line}")
        if any(status in ("missing", "failed") for _, _, status, _ in report):
            self.stdout.write(self.style.WARNING("\nCertains modèles manquent : ajoutez les fichiers indiqués dans data/ puis relancez la commande."))
