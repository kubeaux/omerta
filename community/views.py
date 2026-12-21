from datetime import timedelta

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.models import InviteCode, User
from lists.models import CuratedList
from notifications.models import Notification
from notifications.services import notify
from social.models import EntryComment, Report

from .forms import ActorProfileForm, CallForm, EventForm, GroupForm, ReportForm, WorkCreditForm, WorkForm
from .models import Call, CallReply, Event, EventRSVP, Group, GroupMembership, Work, WorkCredit
from .utils import unique_slug

MAX_INVITES_PER_USER = 3


def call_list(request):
    calls = Call.objects.select_related("author", "group").annotate(reply_count=Count("replies"))
    category = request.GET.get("category", "")
    campus = request.GET.get("campus", "")
    status = request.GET.get("status", "open")
    q = request.GET.get("q", "").strip()

    if status != "all":
        calls = calls.filter(is_open=True)
    if category:
        calls = calls.filter(category=category)
    if campus:
        calls = calls.filter(campus=campus)
    if q:
        calls = calls.filter(Q(title__icontains=q) | Q(body__icontains=q))
    calls = calls.filter(Q(group__isnull=True) | Q(group__is_private=False) | Q(group__memberships__user=request.user)).distinct()

    return render(
        request,
        "community/calls.html",
        {
            "calls": calls[:100],
            "categories": Call.Category.choices,
            "campuses": User.Campus.choices,
            "selected_category": category,
            "selected_campus": campus,
            "selected_status": status,
            "q": q,
        },
    )


def call_create(request):
    if request.method == "POST":
        form = CallForm(request.POST, user=request.user)
        if form.is_valid():
            call = form.save(commit=False)
            call.author = request.user
            call.save()
            messages.success(request, "Annonce publiée.")
            return redirect("community:call_detail", pk=call.pk)
    else:
        form = CallForm(user=request.user, initial={"campus": request.user.campus})
    return render(request, "community/form_page.html", {"title": "Publier une annonce", "form": form, "submit_label": "Publier"})


def call_detail(request, pk):
    call = get_object_or_404(Call.objects.select_related("author", "group"), pk=pk)
    replies = call.replies.select_related("author")
    return render(request, "community/call_detail.html", {"call": call, "replies": replies})


@require_POST
def call_reply(request, pk):
    call = get_object_or_404(Call.objects.select_related("author"), pk=pk)
    body = request.POST.get("body", "").strip()
    if body:
        CallReply.objects.create(call=call, author=request.user, body=body[:1000])
        recipients = {call.author}
        recipients.update(r.author for r in call.replies.select_related("author"))
        recipients.discard(request.user)
        url = reverse("community:call_detail", args=[call.pk])
        for recipient in recipients:
            notify(
                recipient=recipient,
                actor=request.user,
                kind=Notification.Kind.CALL_REPLY,
                target_url=url,
                message=f"{request.user.username} a répondu sur « {call.title} ».",
            )
        messages.success(request, "Réponse envoyée.")
    return redirect("community:call_detail", pk=call.pk)


@require_POST
def call_toggle_open(request, pk):
    call = get_object_or_404(Call, pk=pk, author=request.user)
    call.is_open = not call.is_open
    call.save(update_fields=["is_open"])
    messages.success(request, "Annonce rouverte." if call.is_open else "Annonce clôturée.")
    return redirect("community:call_detail", pk=call.pk)


def event_list(request):
    events = list(
        Event.objects.select_related("work", "group", "created_by")
        .filter(starts_at__gte=timezone.now() - timedelta(hours=4))
        .annotate(
            going_count=Count("rsvps", filter=Q(rsvps__status=EventRSVP.Status.GOING), distinct=True),
            interested_count=Count("rsvps", filter=Q(rsvps__status=EventRSVP.Status.INTERESTED), distinct=True),
        )
    )
    user_rsvps = dict(EventRSVP.objects.filter(user=request.user).values_list("event_id", "status"))
    for event in events:
        event.user_status = user_rsvps.get(event.pk, "")
    return render(request, "community/events.html", {"events": events})


def event_create(request):
    if request.method == "POST":
        form = EventForm(request.POST, user=request.user)
        if form.is_valid():
            event = form.save(commit=False)
            event.created_by = request.user
            event.save()
            messages.success(request, "Événement ajouté à l'agenda.")
            return redirect("community:events")
    else:
        form = EventForm(user=request.user)
    return render(request, "community/form_page.html", {"title": "Ajouter un événement", "form": form, "submit_label": "Ajouter"})


@require_POST
def event_rsvp(request, pk):
    event = get_object_or_404(Event, pk=pk)
    status = request.POST.get("status")
    user_status = ""
    if status in EventRSVP.Status.values:
        existing = EventRSVP.objects.filter(event=event, user=request.user).first()
        if existing and existing.status == status:
            existing.delete()
        else:
            EventRSVP.objects.update_or_create(
                event=event, user=request.user, defaults={"status": status}
            )
            user_status = status
    if getattr(request, "htmx", False):
        going_count = event.rsvps.filter(status=EventRSVP.Status.GOING).count()
        interested_count = event.rsvps.filter(status=EventRSVP.Status.INTERESTED).count()
        return render(
            request,
            "community/_event_rsvp.html",
            {
                "event": event,
                "user_status": user_status,
                "going_count": going_count,
                "interested_count": interested_count,
            },
        )
    return redirect("community:events")


def group_list(request):
    groups = Group.objects.annotate(member_count=Count("memberships"))
    user_group_ids = set(
        GroupMembership.objects.filter(user=request.user).values_list("group_id", flat=True)
    )
    return render(
        request, "community/groups.html", {"groups": groups, "user_group_ids": user_group_ids}
    )


def group_create(request):
    if request.method == "POST":
        form = GroupForm(request.POST)
        if form.is_valid():
            group = form.save(commit=False)
            group.slug = unique_slug(Group, group.name, max_length=85)
            group.created_by = request.user
            group.save()
            GroupMembership.objects.create(
                group=group, user=request.user, role=GroupMembership.Role.MODERATOR
            )
            messages.success(request, "Groupe créé.")
            return redirect("community:group_detail", slug=group.slug)
    else:
        form = GroupForm(initial={"campus": request.user.campus})
    return render(request, "community/form_page.html", {"title": "Créer un groupe", "form": form, "submit_label": "Créer"})


def group_detail(request, slug):
    group = get_object_or_404(Group, slug=slug)
    is_member = GroupMembership.objects.filter(group=group, user=request.user).exists()
    can_view_content = (not group.is_private) or is_member or request.user.is_staff
    members = group.memberships.select_related("user") if can_view_content else []
    calls = group.calls.select_related("author").filter(is_open=True)[:20] if can_view_content else []
    events = group.events.filter(starts_at__gte=timezone.now())[:10] if can_view_content else []
    return render(
        request,
        "community/group_detail.html",
        {
            "group": group,
            "is_member": is_member,
            "can_view_content": can_view_content,
            "members": members,
            "calls": calls,
            "events": events,
        },
    )


@require_POST
def group_toggle(request, slug):
    group = get_object_or_404(Group, slug=slug)
    membership = GroupMembership.objects.filter(group=group, user=request.user).first()
    if membership:
        membership.delete()
        messages.success(request, f"Tu as quitté « {group.name} ».")
    elif group.is_private and not request.user.is_staff:
        messages.error(request, "Ce groupe est privé : demande une invitation au modérateur.")
    else:
        GroupMembership.objects.create(group=group, user=request.user)
        messages.success(request, f"Tu as rejoint « {group.name} ».")
    return redirect("community:group_detail", slug=group.slug)


def work_list(request):
    works = Work.objects.annotate(credit_count=Count("credits"))
    kind = request.GET.get("kind", "")
    q = request.GET.get("q", "").strip()
    if kind:
        works = works.filter(kind=kind)
    if q:
        works = works.filter(Q(title__icontains=q) | Q(author_or_director__icontains=q))
    return render(
        request,
        "community/works.html",
        {"works": works[:100], "kinds": Work.Kind.choices, "selected_kind": kind, "q": q},
    )


def work_create(request):
    if request.method == "POST":
        form = WorkForm(request.POST, request.FILES)
        if form.is_valid():
            work = form.save(commit=False)
            work.slug = unique_slug(Work, work.title, max_length=170)
            work.created_by = request.user
            work.save()
            messages.success(request, "Œuvre ajoutée.")
            return redirect("community:work_detail", slug=work.slug)
    else:
        form = WorkForm()
    return render(
        request,
        "community/form_page.html",
        {"title": "Ajouter une pièce, scène ou court-métrage", "form": form, "submit_label": "Ajouter", "multipart": True},
    )


def work_detail(request, slug):
    work = get_object_or_404(Work.objects.prefetch_related("credits__user"), slug=slug)
    events = work.events.filter(starts_at__gte=timezone.now())[:10]
    related_lists = (
        CuratedList.objects.filter(is_public=True, items__work=work).select_related("owner").distinct()[:10]
    )
    credit_form = WorkCreditForm()
    return render(
        request,
        "community/work_detail.html",
        {
            "work": work,
            "events": events,
            "related_lists": related_lists,
            "credit_form": credit_form,
        },
    )


@require_POST
def work_add_credit(request, slug):
    work = get_object_or_404(Work, slug=slug)
    form = WorkCreditForm(request.POST)
    if form.is_valid():
        credit = form.save(commit=False)
        credit.work = work
        try:
            with transaction.atomic():
                credit.save()
        except IntegrityError:
            messages.error(request, "Ce crédit existe déjà sur cette œuvre.")
        else:
            notify(
                recipient=credit.user,
                actor=request.user,
                kind=Notification.Kind.CREDIT_TAG,
                target_url=reverse("community:work_detail", args=[work.slug]),
                message=f"{request.user.username} t'a crédité sur « {work.title} » ({credit.role}).",
            )
            messages.success(request, "Crédit ajouté.")
    else:
        messages.error(request, "Vérifie le membre et le rôle renseignés.")
    return redirect("community:work_detail", slug=work.slug)


def directory(request):
    members = User.objects.filter(is_active=True).order_by("-is_verified_student", "username")
    campus = request.GET.get("campus", "")
    track = request.GET.get("track", "")
    scenes = request.GET.get("scenes") == "1"
    shoots = request.GET.get("shoots") == "1"
    q = request.GET.get("q", "").strip()

    if campus:
        members = members.filter(campus=campus)
    if track:
        members = members.filter(track=track)
    if scenes:
        members = members.filter(available_for_scenes=True)
    if shoots:
        members = members.filter(available_for_shoots=True)
    if q:
        members = members.filter(
            Q(username__icontains=q) | Q(promo__icontains=q) | Q(bio__icontains=q)
        )
    return render(
        request,
        "community/directory.html",
        {
            "members": members[:120],
            "campuses": User.Campus.choices,
            "tracks": User.Track.choices,
            "selected_campus": campus,
            "selected_track": track,
            "scenes": scenes,
            "shoots": shoots,
            "q": q,
        },
    )


def actor_profile_edit(request):
    if request.method == "POST":
        form = ActorProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Profil acteur mis à jour.")
            return redirect("community:actor_profile_edit")
    else:
        form = ActorProfileForm(instance=request.user)
    return render(
        request,
        "community/actor_profile_edit.html",
        {"form": form},
    )


def invites_view(request):
    my_invites = InviteCode.objects.filter(created_by=request.user)
    used_slots = my_invites.count()
    remaining = None if request.user.is_staff else max(0, MAX_INVITES_PER_USER - used_slots)
    return render(
        request,
        "community/invites.html",
        {"invites": my_invites, "remaining": remaining, "max_invites": MAX_INVITES_PER_USER},
    )


@require_POST
def invite_create(request):
    note = request.POST.get("note", "").strip()[:120]
    with transaction.atomic():
        locked_user = User.objects.select_for_update().get(pk=request.user.pk)
        count = InviteCode.objects.filter(created_by=locked_user).count()
        if not locked_user.is_staff and count >= MAX_INVITES_PER_USER:
            messages.error(request, f"Quota atteint ({MAX_INVITES_PER_USER} invitations max).")
            return redirect("community:invites")
        InviteCode.objects.create(
            created_by=locked_user,
            max_uses=1,
            expires_at=timezone.now() + timedelta(days=30),
            note=note,
        )
    messages.success(request, "Code d'invitation généré (valable 30 jours).")
    return redirect("community:invites")


def report_target(request, target_type, pk):
    target_map = {
        "call": (Call, "call", lambda o: f"Annonce « {o.title} »", lambda o: reverse("community:call_detail", args=[o.pk])),
        "call_reply": (CallReply, "call_reply", lambda o: f"Réponse de {o.author}", lambda o: reverse("community:call_detail", args=[o.call_id])),
        "entry_comment": (EntryComment, "entry_comment", lambda o: f"Commentaire de {o.author}", lambda o: reverse("interactions:entry_detail", args=[o.entry_id])),
        "work": (Work, "work", lambda o: f"Œuvre « {o.title} »", lambda o: reverse("community:work_detail", args=[o.slug])),
    }
    if target_type not in target_map:
        raise Http404
    model, field_name, label_fn, fallback_fn = target_map[target_type]
    obj = get_object_or_404(model, pk=pk)
    fallback = fallback_fn(obj)
    next_url = request.POST.get("next") or request.GET.get("next") or fallback
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = fallback

    if request.method == "POST":
        form = ReportForm(request.POST)
        if form.is_valid():
            report = form.save(commit=False)
            report.reporter = request.user
            setattr(report, field_name, obj)
            try:
                with transaction.atomic():
                    report.save()
            except IntegrityError:
                messages.error(request, "Tu as déjà signalé ce contenu.")
            else:
                messages.success(request, "Signalement envoyé à la modération.")
            return redirect(next_url)
    else:
        form = ReportForm()

    return render(
        request,
        "community/report_target.html",
        {"form": form, "target_label": label_fn(obj), "next_url": next_url},
    )
