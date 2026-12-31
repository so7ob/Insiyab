import csv
import re
from django.http import HttpResponse, JsonResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from .domain import application, selected, labels, FIELDS
from .tally import responses


def safe(value):
    if isinstance(value, str):
        value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value)
    if isinstance(value, str) and re.match(
        r"^(?:[\t\r\n]|[\s\u2000-\u206F\ufeff]*[=+\-@＝＋＠－])", value
    ):
        return "'" + value
    return value


def download(rr, filetype, user=None, app=None):
    cat = rr.catalog
    head = [
        "رقم التطبيق",
        "التطبيق",
        "المعرف",
        "المشارك",
        "آخر تعديل",
        "الفكرة",
        "نجوم الفكرة",
        "الرمز",
        "نجوم الرمز",
        "النمط",
        "نجوم النمط",
        "اللوحة",
        "نجوم الألوان",
        "الألوان",
        "الملاحظة",
    ]
    packed = any(a.get("artwork") for a in cat["apps"])
    if packed:
        head.extend(["النوع", "هوية الرسم", "إصدار النمط"])
    version = "4.1" if rr.angle_policy else "4.0"
    if rr.angle_policy:
        from .angles import point
        from .tally import ratings
        sections = ratings(rr, True)["apps"]
        groups = {(aid, row["source"]["artworkId"], point(v)):row
                  for aid, section in sections.items() for row in section["directions"] for v in row["members"]}
        head.extend(["رسم المنظر", "إصدار الرسم", "إصدار النمط للمنظر", "بصمة المجسم", "السمت", "الارتفاع",
                     "التقريب", "مؤكد", "نجوم الزاوية", "مجموعة الاتجاه", "المؤيدون", "المقيّمون", "المتوسط",
                     "سمت الاعتماد", "ارتفاع الاعتماد", "تقريب الاعتماد"])
    table = [head]
    raw = []
    detail = [["التطبيق", "المعرف", "البند", "الخيار", "عدد النجوم", "مختار"]]
    from .domain import tags

    for uid, name, n, at, v in responses(rr, user):
        if app and app != n:
            continue
        names = labels(cat, v["choice"])
        stars = selected(v)
        a = application(cat, n)["full"]
        direction = {}
        extra = [None]*16
        if rr.angle_policy and (angle := v.get("viewVote")):
            view, ref = angle["view"], angle["source"]
            group = groups[n, ref["artworkId"], point(view)]
            section = sections[n]
            approved = (section["approvedView"] if section["approved"] and
                        section["approved"].get("artworkId") == v["choice"].get("artworkId") else None)
            direction = {"direction": dict(policy=rr.angle_policy, approved=approved,
                                            **{k:group[k] for k in ("key","votes","n","avg","view")})}
            extra = [ref["artworkId"], ref["revision"], ref["edition"], ref["modelSha"], *point(view),
                     view["zoom"], True, angle["stars"], group["key"], group["votes"], group["n"], group["avg"],
                     *(list(point(approved))+[approved["zoom"]] if approved else [None]*3)]
        if filetype == "json":
            raw.append(
                dict(
                    schema="insiyab.vote/"+version, **direction,
                    id=uid,
                    voter=name,
                    appId=n,
                    updatedAt=at,
                    selected={**names, "app": a, "scores": stars},
                    **v,
                )
            )
            continue
        cells = [n, a, uid, name, at.isoformat()]
        for f in FIELDS:
            cells.extend([names[f], stars.get(f)])
        table.append([*cells, " / ".join(v["choice"]["colors"]), v["note"]])
        if packed:
            c = v["choice"]
            table[-1].extend([c.get("kind"), c.get("artworkId"), (rr.style_versions or {}).get(c["style"])])
        if rr.angle_policy:
            table[-1].extend(extra)
        if filetype == "xlsx":
            for field, key in tags(v["choice"]).items():
                for k, score in v["ratings"][field].items():
                    detail.append([a, uid, field, k, score, "نعم" if key == k else ""])
    if filetype == "json":
        obj = raw[0] if app and len(raw) == 1 else dict(schema="insiyab.bundle/"+version, ballots=raw)
        res = JsonResponse(
            dict(round=rr.title, roundId=rr.pk, **obj),
            json_dumps_params={"ensure_ascii": False, "indent": 1},
        )
    elif filetype == "csv":
        res = HttpResponse(content_type="text/csv; charset=utf-8")
        res.write("\ufeff")
        csv.writer(res, quoting=csv.QUOTE_ALL).writerows([safe(v) for v in row] for row in table)
    else:
        res = HttpResponse(
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        book = Workbook()
        for ws, rows, title in [
            (book.active, table, "الاختيارات"),
            (book.create_sheet(), detail, "كل التقييمات"),
        ]:
            ws.title = title
            ws.sheet_view.rightToLeft = True
            ws.freeze_panes = "B2"
            for row in rows:
                ws.append([safe(x) for x in row])
            for col, cell in enumerate(ws[1], 1):
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="593EAA")
                ws.column_dimensions[get_column_letter(col)].width = (
                    32 if col in (4, 5, 6, 8, 14, 15) else 20
                )
            ws.auto_filter.ref = ws.dimensions
        book.save(res)
    res["Content-Disposition"] = (
        f'attachment; filename="Insiyab-R{rr.pk}-{"mine" if user else "all"}.{filetype}"'
    )
    return res
