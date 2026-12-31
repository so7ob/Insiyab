from django.test import TestCase, override_settings
from django.contrib.auth.models import User
from django.http import QueryDict
from ballots.design import workspace,published,voting_copy
from ballots.domain import clean_choice
from ballots.editions import heads, publish_style
from ballots.models import Collection, DesignSubmission, IconRevision
from .test_editor import SVG


@override_settings(INS_ICON_EDITOR=True,SECURE_SSL_REDIRECT=False)
class ReviewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(username="writer")
        self.admin = User.objects.create(username="reviewer",is_superuser=True)
        self.client.force_login(self.user)
        self.src=dict(scope="library",version=published().pk,app="sales",style="v1",slot="n")
        self.doc=dict(schema="insiyab.icon/1",svg=SVG)
        self.item=self.post("save",source=self.src,document=self.doc,revision=0,token="a"*32,name="تجربة").json()

    def post(self,op,**data):
        return self.client.post("/editor/api/",dict(op=op,**data),content_type="application/json")

    def submit(self):
        return self.post("submit",version=self.item["version"],app="sales",style="v1",idea=1,rights=True)

    def decide(self,action,reason=""):
        return self.client.post("/editor/review/",dict(submission=DesignSubmission.objects.get().pk,
            action=action,reason=reason,revision=workspace().updated_at.isoformat()))

    def test_fixed_submission_and_single_style(self):
        old=voting_copy(QueryDict())
        self.assertEqual(self.submit().status_code,200)
        proposal=DesignSubmission.objects.get()
        self.assertEqual(self.decide("accept").status_code,403)
        self.assertEqual(self.post("save",project=self.item["id"],name="تجربة",revision=1,
            token="b"*32,document=dict(self.doc,svg=SVG.replace("F39D46","AAAAAA"))).status_code,200)
        self.assertIn("F39D46",proposal.version.document["svg"])
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/editor/review/").status_code,200)
        self.assertEqual(self.decide("accept").status_code,302)
        draft=heads()["v1"]
        self.assertEqual(draft.state,"draft")
        sales=lambda rr: next(a for a in rr.catalog["apps"] if a["slug"]=="sales")
        self.assertEqual(len(sales(voting_copy(QueryDict()))["ideas"][0]),6)
        draft.state="approved"
        draft.save()
        publish_style(draft,self.admin)
        rr=voting_copy(QueryDict())
        self.assertEqual(len(sales(old)["ideas"][0]),6)
        a=sales(rr)
        self.assertEqual(len(a["ideas"][0]),7)
        label,key=a["ideas"][0][-1]
        self.assertEqual(label,"تجربة")
        extra=a["extras"][key]
        self.assertEqual(extra["onlyStyle"],"v1")
        c=dict(appId=a["id"],style="v1",idea=1,variant=4,ref="",palette="default",colors=extra["colors"])
        clean_choice(rr,a["id"],c)
        with self.assertRaises(ValueError):
            clean_choice(rr,a["id"],dict(c,style="v3"))
        self.client.force_login(User.objects.create(username="reader"))
        self.assertEqual(self.client.get(extra["url"]).status_code,200)
        self.assertEqual(self.client.get(self.item["preview"]).status_code,404)
        with self.settings(INS_ICON_EDITOR=False):
            self.assertEqual(self.client.get(extra["url"]).status_code,200)

    def test_private_collection_replace_and_review_reason(self):
        group=Collection.objects.create(user=self.user,name="أ")
        data=dict(group=group.id,version=self.item["version"],revision=group.revision)
        self.assertEqual(self.post("collect",**data).status_code,200)
        group.refresh_from_db()
        data["revision"]=group.revision
        self.assertEqual(self.post("collect",**data).status_code,409)
        self.assertEqual(self.post("collect",replace=True,**data).status_code,200)
        self.assertEqual(group.icons.count(),1)
        snapshot=self.post("load",source=dict(scope="collection",group=group.pk,app="sales")).json()
        self.assertEqual(snapshot["revision"],0)
        self.assertIn("F39D46",snapshot["content"])
        self.assertEqual(self.submit().status_code,200)
        self.client.force_login(self.admin)
        self.assertEqual(self.decide("reject").status_code,400)
        self.assertEqual(self.decide("reject","أعد ضبط الحواف").status_code,302)
        self.assertEqual(DesignSubmission.objects.get().status,"reject")
        self.assertEqual(IconRevision.objects.count(),1)
