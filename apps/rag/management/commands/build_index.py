"""Build (or rebuild) the RAG vector index from donor records."""
from django.core.management.base import BaseCommand

from apps.rag.pipeline import index_donors


class Command(BaseCommand):
    help = "Embed donor records and build the FAISS vector index."

    def handle(self, *args, **opts):
        count = index_donors()
        if count:
            self.stdout.write(self.style.SUCCESS(f"Indexed {count} donor documents."))
        else:
            self.stdout.write(self.style.WARNING("No documents indexed. Seed donors first."))
