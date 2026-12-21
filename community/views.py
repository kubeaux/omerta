from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Call, CallReply, Event, EventRSVP, Group, Work


def call_list(request):
    calls = Call.objects.select_related("author", "group").filter(is_open=True)
    category = request.GET.get("category", "")
    campus = request.GET.get("campus", "")
    if category:
        calls = calls.filter(category=category)
    if campus:
        calls = calls.filter(campus=campus)
    return render(
        request,
        "community/calls.html",
        {
            "calls": calls,
            "categories": Call.Category.choices,
            "selected_category": category,
            "selected_campus": campus,
        },
    )


def call_detail(request, pk):
    call = get_object_or_404(Call.objects.select_related("author", "group"), pk=pk)
    replies = call.replies.select_related("author")
    return render(request, "community/call_detail.html", {"call": call, "replies": replies})


@require_POST
def call_reply(request, pk):
    call = get_object_or_404(Call, pk=pk)
    body = request.POST.get("body", "").strip()
    if body:
        CallReply.objects.create(call=call, author=request.user, body=body[:1000])
    return redirect("community:call_detail", pk=call.pk)


def event_list(request):
    events = Event.objects.select_related("work", "group").filter(starts_at__gte=timezone.now())
    user_rsvps = dict(EventRSVP.objects.filter(user=request.user).values_list("event_id", "status"))
    return render(request, "community/events.html", {"events": events, "user_rsvps": user_rsvps})


@require_POST
def event_rsvp(request, pk):
    event = get_object_or_404(Event, pk=pk)
    status = request.POST.get("status")
    if status in EventRSVP.Status.values:
        EventRSVP.objects.update_or_create(event=event, user=request.user, defaults={"status": status})
    return redirect("community:events")


def group_list(request):
    groups = Group.objects.all()
    return render(request, "community/groups.html", {"groups": groups})


def work_list(request):
    works = Work.objects.all()
    return render(request, "community/works.html", {"works": works})


def work_detail(request, slug):
    work = get_object_or_404(Work.objects.prefetch_related("credits__user"), slug=slug)
    return render(request, "community/work_detail.html", {"work": work})
