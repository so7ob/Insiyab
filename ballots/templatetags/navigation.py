"""The launcher and server-rendered pages share one role-aware set of links."""
from django.conf import settings
from django import template
from django.urls import reverse

from ballots.views import default_round, rounds

register = template.Library()


def section(request):
    route = request.resolver_match.url_name
    if request.path.startswith("/design-system/"):
        return "design"
    if route == "manage" or request.path.startswith("/studio/"):
        return "manage"
    if route in ("collections", "collection"):
        return "collections"
    if route in ("users", "user_edit", "user_create", "user_password"):
        return "users"
    if route == "invitations":
        return "invitations"
    if route in ("editor", "editor_review"):
        return route
    if route == "home":
        return "home"
    return "profile"


@register.inclusion_tag("navigation.html", takes_context=True)
def navigation(context, launcher=False):
    request = context["request"]
    user = request.user
    if launcher:
        current = context["rr"]
    else:
        # Recheck access on every page. A previously selected round may now be hidden.
        visible = rounds(user).only("visibility", "status")
        editor_round = context.get("editor", {}).get("scope", {}).get("round")
        selected = editor_round or request.session.get("sidebar_round")
        current = (visible.filter(pk=selected).first() if selected else None) or default_round(visible)

    home = reverse("home")
    if current:
        home += f"?round={current.pk}"
    links = [("home", "التطبيقات", home), ("collections", "مجموعاتي", reverse("collections"))]
    if settings.INS_ICON_EDITOR:
        links.append(("editor", "محرّر الرموز", reverse("editor")))
        links.append(("editor_review", "مراجعات الرموز", reverse("editor_review")))
    if current:
        links += [("mine", "تقييماتي", home + "&page=mine"),
                  ("results", "النتائج", home + "&page=results")]
        if current.can_see(user):
            links.append(("winners", "الفائزون", home + "&page=winners"))
    if user.is_superuser:
        links += [("manage", "الجولات", reverse("manage")),
                  ("design", "نظام التصميم", reverse("design")),
                  ("users", "المستخدمون", reverse("users")),
                  ("invitations", "الدعوات", reverse("invitations"))]
    active = section(request)
    title = next((label for key, label, url in links if key == active), "حسابي")
    return {"user": user, "home": home, "links": links, "active": active, "title": title,
            "launcher": launcher, "csrf_token": context["csrf_token"]}


@register.simple_tag
def icon_editor():
    return settings.INS_ICON_EDITOR
