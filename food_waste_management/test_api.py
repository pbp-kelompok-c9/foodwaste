from datetime import timedelta

from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from discovery_dashboard.models import PickupClaim
from .tests import ManagementTestBase


class MobileReviewTests(ManagementTestBase):
    def setUp(self):
        self.api = APIClient()
        self.report = self.make_report()
        self.base = f"/api/management/reviews/{self.report.pk}/"
        self.claim = PickupClaim.objects.create(
            report=self.report, user=self.peserta, status=PickupClaim.Status.REVIEW,
            expired_at=timezone.now() + timedelta(minutes=30),
        )
        self.claim_url = f"/api/management/claims/{self.claim.pk}/"

    def login(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.api.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_access(self):
        for user, expected in [(None, 401), (self.peserta, 403)]:
            if user:
                self.login(user)
            for path in ["/api/management/reviews/", self.base]:
                self.assertEqual(self.api.get(path).status_code, expected)
            for action in ["accept/", "reject/", "handling/", "follow-up/"]:
                self.assertEqual(self.api.post(self.base + action, {}).status_code, expected)
            for action in ["approve/", "reject/"]:
                self.assertEqual(self.api.post(self.claim_url + action, {}).status_code, expected)
        self.claim.refresh_from_db()
        self.assertEqual(self.claim.status, PickupClaim.Status.REVIEW)

    def test_review_through_completion(self):
        self.login(self.staff)
        row = self.api.get("/api/management/reviews/").data[0]
        self.assertEqual(row["report_id"], str(self.report.pk))
        self.assertEqual(row["report"]["reported_by"], self.peserta.username)
        self.assertEqual(self.api.get(self.base).data, row)
        self.assertEqual(self.api.post(self.base+"reject/", {"reason": " "}).status_code, 400)
        row = self.api.post(self.base+"accept/").data["data"]
        self.assertEqual(row["next_handling"], "sudah_diperiksa")
        row = self.api.post(self.base+"handling/", {"handling_status": row["next_handling"]}).data["data"]
        self.assertTrue(row["can_set_follow_up"])
        self.assertEqual(self.api.post(self.base+"handling/", {"handling_status": "selesai"}).status_code, 400)
        self.api.post(self.base+"follow-up/", {"follow_up": "dibagikan"})
        row = self.api.post(self.base+"handling/", {"handling_status": "selesai"}).data["data"]
        self.assertIsNone(row["next_handling"])
        self.assertEqual(row["follow_up"], "dibagikan")

    def test_reject_report(self):
        self.login(self.staff)
        row = self.api.post(self.base+"reject/", {"reason": "Foto buram"}).data["data"]
        self.assertEqual(row["rejection_reason"], "Foto buram")
        self.assertEqual(self.api.post(self.base+"accept/").status_code, 400)

    def test_approve_requires_photo_and_decision_is_final(self):
        self.login(self.staff)
        self.assertEqual(self.api.post(self.claim_url+"approve/").status_code, 400)
        self.claim.proof_photo = "pickup_proofs/sample.jpg"
        self.claim.save()
        result = self.api.post(self.claim_url+"approve/").data["data"]["pickup_claims"][0]
        self.assertEqual(result["status"], "SUCCESS")
        self.assertTrue(result["completed_at"])
        self.assertEqual(self.api.post(self.claim_url+"reject/").status_code, 400)

    def test_reject_pickup(self):
        self.login(self.staff)
        result = self.api.post(self.claim_url+"reject/").data["data"]["pickup_claims"][0]
        self.assertEqual(result["status"], "REJECTED")
        self.assertIsNone(result["completed_at"])
