"""Create the demo login (demo / demo12345) used in the README and UI hint."""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

User = get_user_model()


class Command(BaseCommand):
    help = "Create the demo user (demo / demo12345)."

    def handle(self, *args, **opts):
        user, created = User.objects.get_or_create(
            username="demo", defaults={"email": "demo@m7corp.example"}
        )
        user.set_password("demo12345")
        user.save()
        msg = "Created" if created else "Updated"
        self.stdout.write(self.style.SUCCESS(f"{msg} demo user (demo / demo12345)."))
