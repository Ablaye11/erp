from django.core.management.base import BaseCommand
from attendance.models import PointeuseDevice
from attendance.services import sync_tcp_device


class Command(BaseCommand):
    help = "Synchronise toutes les pointeuses TCP/IP actives."

    def handle(self, *args, **options):
        devices = PointeuseDevice.objects.filter(connection_type='TCP_IP', is_active=True)
        if not devices.exists():
            self.stdout.write("Aucune pointeuse TCP/IP active.")
            return
        for device in devices:
            created, err = sync_tcp_device(device)
            if err:
                self.stderr.write(f"[{device.name}] Erreur : {err}")
            else:
                self.stdout.write(f"[{device.name}] {created} nouveau(x) pointage(s) synchronisé(s).")

