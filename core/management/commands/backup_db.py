import shutil
from datetime import datetime
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Sauvegarde la base de données SQLite dans le dossier backups/."

    def handle(self, *args, **options):
        db_path = Path(settings.BASE_DIR) / 'db.sqlite3'
        if not db_path.exists():
            self.stderr.write("Fichier db.sqlite3 introuvable.")
            return
        backup_dir = Path(settings.BASE_DIR) / 'backups'
        backup_dir.mkdir(exist_ok=True)
        stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        dest = backup_dir / f"db_backup_{stamp}.sqlite3"
        shutil.copy2(db_path, dest)
        self.stdout.write(f"Sauvegarde créée : {dest}")

