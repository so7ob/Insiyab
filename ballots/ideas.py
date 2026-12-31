"""An icon belongs to exactly one idea in its application's catalog."""
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import render

from .studio import _context, _app


def validate_links(catalog):
    # The positions are part of the existing ballot contract. Never renumber them
    # on read or silently assign an orphan to the first available idea.
    try:
        for app in catalog["apps"]:
            rows = app["ideas"]
            seen = set()
            if not rows:
                raise ValueError
            for row in rows:
                if len(row) < 3 or not row[0].strip() or not row[1].strip():
                    raise ValueError
                for label, token in row[2:]:
                    if not label.strip() or not token or token in seen:
                        raise ValueError
                    seen.add(token)
                    if token.startswith("user_") and token not in app.get("extras", {}):
                        raise ValueError
            if set(app.get("extras", {})) - seen:
                raise ValueError
            for key in catalog["styles"]:
                idea, variant, name = app["native"][key]
                if key in app.get("artwork", {}):
                    if (idea is not None or variant is not None or not name.strip() or
                            len(rows) < 5 or any(len(row) < 6 for row in rows[:5])):
                        raise ValueError
                    continue
                if (type(idea) is not int or type(variant) is not int or
                        not 1 <= idea <= len(rows) or not 0 <= variant < len(rows[idea-1])-2
                        or not name.strip()):
                    raise ValueError
    except (ValueError, TypeError, KeyError, AttributeError, IndexError) as error:
        raise ValueError("يجب ربط كل رمز بفكرة صالحة في التطبيق نفسه.") from error


@login_required
def directory(request):
    from .design import workspace
    if not request.user.is_superuser:
        raise PermissionDenied
    work = workspace()
    apps = work.catalog["apps"]
    aid = request.GET.get("app", str(apps[0]["id"]))
    if not aid.isdecimal() or len(aid) > 9:
        raise Http404
    app = _app(work, int(aid))
    ctx = _context(work, request.GET.get("style"))
    key = ctx["key"]
    rows = []
    for i, row in enumerate(app["ideas"], 1):
        variants = []
        for v, (label, token) in enumerate(row[2:]):
            styles = [s["name"] for k, s in work.catalog["styles"].items()
                      if app["native"][k][:2] == [i, v]]
            variants.append(dict(label=label, index=v, styles=styles,
                                 fixed=token in ("@official", "@app") and key not in app.get("artwork", {})))
        rows.append(dict(heading=row[0], description=row[1], number=i, icons=variants))
    ctx.update(rows=rows, selected_app=app, applications=apps, styles=work.catalog["styles"].items(),
               count=sum(len(r["icons"]) for r in rows), key=key)
    return render(request, "studio/ideas.html", ctx)
