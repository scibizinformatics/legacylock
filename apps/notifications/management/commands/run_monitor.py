from django.core.management.base import BaseCommand

from apps.contracts.tasks import run_monitor_pass


class Command(BaseCommand):
    help = "One monitoring pass: sync every contract from the chain, refresh pending transactions, emit events."

    def handle(self, *args, **options):
        result = run_monitor_pass()
        self.stdout.write(f"synced={result['synced']} failed={result['failed']}")
