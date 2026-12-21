from datetime import timedelta

from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .exporter import journal_csv_response
from .forms import ImportForm
from .importer import TMDB_DOWN_MESSAGE, process_batch
from .models import ImportJob, ImportRow
from .parser import ParseError, parse

MAX_JOBS_PER_DAY = 10
PROBLEM_ROWS_SHOWN = 200


def import_upload(request):
    form = ImportForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        since = timezone.now() - timedelta(days=1)
        if ImportJob.objects.filter(user=request.user, created_at__gte=since).count() >= MAX_JOBS_PER_DAY:
            form.add_error(None, "Trop d'imports aujourd'hui. Réessaie demain.")
        else:
            kind = form.cleaned_data["kind"]
            uploaded = form.cleaned_data["file"]
            try:
                parsed = parse(uploaded.read(), kind)
            except ParseError as exc:
                form.add_error("file", str(exc))
            else:
                with transaction.atomic():
                    job = ImportJob.objects.create(user=request.user, kind=kind, filename=uploaded.name[:200])
                    ImportRow.objects.bulk_create(
                        ImportRow(
                            job=job,
                            line=row["line"],
                            title=row["title"],
                            year=row["year"],
                            tmdb_id=row["tmdb_id"],
                            rating=row["rating"],
                            watched_on=row["watched_on"],
                            review=row["review"],
                            rewatch=row["rewatch"],
                            status=ImportRow.Status.ERROR if row["problem"] else ImportRow.Status.PENDING,
                            message=row["problem"],
                        )
                        for row in parsed.rows
                    )
                return redirect("import_job", pk=job.pk)
    return render(request, "letterboxd/import_form.html", {"form": form})


def _job_for(request, pk):
    return get_object_or_404(ImportJob, pk=pk, user=request.user)


def import_job(request, pk):
    job = _job_for(request, pk)
    problems = job.rows.exclude(status__in=[ImportRow.Status.PENDING, ImportRow.Status.IMPORTED])
    context = {"job": job, "counts": job.counts(), "problems": problems[:PROBLEM_ROWS_SHOWN]}
    return render(request, "letterboxd/import_job.html", context)


@require_POST
def import_step(request, pk):
    job = _job_for(request, pk)
    handled, tmdb_down = process_batch(job)
    counts = job.counts()
    if "application/json" in request.headers.get("Accept", ""):
        return JsonResponse({"handled": handled, "tmdb_down": tmdb_down, **counts})
    return redirect("import_job", pk=job.pk)


@require_POST
def import_retry(request, pk):
    job = _job_for(request, pk)
    # Seules les lignes en échec à cause de TMDB sont relancées : une date illisible le restera.
    job.rows.filter(status=ImportRow.Status.ERROR, message=TMDB_DOWN_MESSAGE).update(
        status=ImportRow.Status.PENDING, message=""
    )
    return redirect("import_job", pk=job.pk)


def export_journal(request):
    return journal_csv_response(request.user)
