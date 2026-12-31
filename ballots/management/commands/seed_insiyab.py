from django.core.management.base import BaseCommand
from django.utils.timezone import now
from django.db import transaction
from ballots.models import Round
from ballots.domain import initial
from ballots.artwork.library import retire_raff


class Command(BaseCommand):
    help = "Check original artwork and initialize an empty database once."

    @transaction.atomic
    def handle(self, *args, **options):
        catalog = initial(verify=True)
        if Round.objects.exists():
            self.stdout.write("Catalog verified. Existing rounds unchanged.")
            return
        Round.objects.create(title="الجولة الأولى", status="open", catalog=retire_raff(catalog), opened_at=now())
        self.stdout.write(self.style.SUCCESS("Insiyab V4.4.0 initialized. 74 apps, 7 styles."))
