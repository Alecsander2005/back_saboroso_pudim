from django.test import TestCase

from .models import StoreSettings
from .serializers import StoreSettingsSerializer


class StoreSettingsSerializerTests(TestCase):
    def test_requires_both_closure_dates(self):
        serializer = StoreSettingsSerializer(data={
            "periodo_fechamento_inicio": "2026-12-01",
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("periodo_fechamento_fim", serializer.errors)

    def test_rejects_closure_end_before_start(self):
        serializer = StoreSettingsSerializer(data={
            "periodo_fechamento_inicio": "2026-12-02",
            "periodo_fechamento_fim": "2026-12-01",
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("periodo_fechamento_fim", serializer.errors)

    def test_can_clear_both_closure_dates(self):
        settings = StoreSettings.objects.create(
            periodo_fechamento_inicio="2026-12-01",
            periodo_fechamento_fim="2026-12-02",
        )
        serializer = StoreSettingsSerializer(
            settings,
            data={
                "periodo_fechamento_inicio": None,
                "periodo_fechamento_fim": None,
            },
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
