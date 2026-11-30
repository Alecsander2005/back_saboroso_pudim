from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from store.models import StoreSettings

from .serializers import OrderCreateSerializer
from .viacep import lookup_cep


class OrderCreateSerializerTests(TestCase):
    def test_rejects_orders_during_scheduled_closure(self):
        today = timezone.localdate()
        StoreSettings.objects.create(
            periodo_fechamento_inicio=today,
            periodo_fechamento_fim=today + timedelta(days=2),
        )

        serializer = OrderCreateSerializer(data={
            "customer_name": "Cliente",
            "customer_whatsapp": "11999999999",
            "delivery_method": "retirada",
            "items": [{"product_id": 1, "size_id": 1, "quantity": 1}],
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("pausa programado", str(serializer.errors))

    @patch(
        "orders.serializers.lookup_cep",
        return_value={
            "cep": "12345-678",
            "logradouro": "Rua Um",
            "complemento": "",
            "bairro": "Centro",
        },
    )
    def test_fills_delivery_address_from_cep(self, lookup_cep):
        serializer = OrderCreateSerializer(data={
            "customer_name": "Cliente",
            "customer_whatsapp": "11999999999",
            "delivery_method": "entrega",
            "address_cep": "12345-678",
            "address_numero": "10",
            "items": [{"product_id": 1, "size_id": 1, "quantity": 1}],
        })

        self.assertTrue(serializer.is_valid(), serializer.errors)
        lookup_cep.assert_called_once_with("12345-678")
        self.assertEqual(
            serializer.validated_data["address_cep"],
            "12345-678",
        )
        self.assertEqual(serializer.validated_data["address_rua"], "Rua Um")
        self.assertEqual(serializer.validated_data["address_bairro"], "Centro")

    @patch(
        "orders.views.lookup_cep",
        return_value={
            "cep": "12345-678",
            "logradouro": "Rua Um",
            "complemento": "",
            "bairro": "Centro",
        },
    )
    def test_cep_lookup_endpoint_is_public(self, lookup_cep):
        response = APIClient().get(
            "/api/orders/orders/cep/",
            {"cep": "12345-678"},
            secure=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["bairro"], "Centro")
        lookup_cep.assert_called_once_with("12345-678")

    @patch("orders.viacep.urlopen")
    def test_lookup_cep_calls_viacep(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = (
            b'{"cep":"01001-000","logradouro":"Praca da Se",'
            b'"complemento":"", "bairro":"Se"}'
        )

        result = lookup_cep("01001-000")

        urlopen.assert_called_once_with(
            "https://viacep.com.br/ws/01001000/json/",
            timeout=5,
        )
        self.assertEqual(result["logradouro"], "Praca da Se")
