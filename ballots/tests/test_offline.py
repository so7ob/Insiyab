import hashlib
from django.test import SimpleTestCase
from ballots.offline import blank_parts


class OfflineTest(SimpleTestCase):
    def test_exact_empty_original(self):
        digest = hashlib.sha256()
        for data in blank_parts():
            digest.update(data)
        self.assertEqual(
            digest.hexdigest(), "3d737601baa819d19bd1c5f41f8c8550a620e22ea57dd0262c84f234616dd662"
        )
