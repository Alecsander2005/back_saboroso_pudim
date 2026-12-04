from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from store.models import StoreSettings

from .models import Order, OrderItem, OrderStatusHistory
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

    def test_rejects_delivery_date_in_the_past(self):
        serializer = OrderCreateSerializer(data={
            "customer_name": "Cliente",
            "customer_whatsapp": "11999999999",
            "delivery_date": (timezone.localdate() - timedelta(days=1)).isoformat(),
            "delivery_method": "retirada",
            "items": [{"product_id": 1, "size_id": 1, "quantity": 1}],
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("delivery_date", serializer.errors)

    def test_rejects_delivery_date_during_scheduled_closure(self):
        today = timezone.localdate()
        StoreSettings.objects.create(
            periodo_fechamento_inicio=today + timedelta(days=1),
            periodo_fechamento_fim=today + timedelta(days=2),
        )
        serializer = OrderCreateSerializer(data={
            "customer_name": "Cliente",
            "customer_whatsapp": "11999999999",
            "delivery_date": (today + timedelta(days=1)).isoformat(),
            "delivery_method": "retirada",
            "items": [{"product_id": 1, "size_id": 1, "quantity": 1}],
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("delivery_date", serializer.errors)

    def test_order_generates_unique_six_digit_tracking_codes(self):
        first_order = Order.objects.create(
            customer_name="Cliente 1",
            customer_whatsapp="11999999999",
            delivery_method="retirada",
        )
        second_order = Order.objects.create(
            customer_name="Cliente 2",
            customer_whatsapp="11888888888",
            delivery_method="retirada",
        )

        self.assertRegex(first_order.tracking_code, r"^[A-Z0-9]{6}$")
        self.assertRegex(second_order.tracking_code, r"^[A-Z0-9]{6}$")
        self.assertNotEqual(first_order.tracking_code, second_order.tracking_code)

    @patch(
        "orders.models.secrets.choice",
        side_effect=list("A1B2C3"),
    )
    def test_tracking_code_can_contain_letters_and_numbers(self, choose_character):
        order = Order.objects.create(
            customer_name="Cliente",
            customer_whatsapp="11999999999",
            delivery_method="retirada",
        )

        self.assertEqual(order.tracking_code, "A1B2C3")
        self.assertEqual(choose_character.call_count, 6)

    @patch(
        "orders.models.generate_order_tracking_code",
        side_effect=["A1B2C3", "A1B2C3", "D4E5F6"],
    )
    def test_retries_when_tracking_code_already_exists(self, generate_code):
        Order.objects.create(
            customer_name="Cliente 1",
            customer_whatsapp="11999999999",
            delivery_method="retirada",
        )

        order = Order.objects.create(
            customer_name="Cliente 2",
            customer_whatsapp="11888888888",
            delivery_method="retirada",
        )

        self.assertEqual(order.tracking_code, "D4E5F6")
        self.assertEqual(generate_code.call_count, 3)

    def test_order_status_can_be_checked_without_authentication(self):
        order = Order.objects.create(
            customer_name="Cliente",
            customer_whatsapp="11999999999",
            delivery_method="retirada",
            total="12.50",
        )
        OrderItem.objects.create(
            order=order,
            product_name="Pudim de Café",
            size="500g",
            quantity=1,
            price="12.50",
        )
        OrderStatusHistory.objects.create(
            order=order,
            status="pendente",
        )

        response = APIClient().get(
            "/api/orders/orders/track/",
            {"code": order.tracking_code.lower()},
            secure=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tracking_code"], order.tracking_code)
        self.assertEqual(response.data["status"], "pendente")
        self.assertEqual(response.data["delivery_method"], "retirada")
        self.assertEqual(response.data["total"], "12.50")
        item = response.data["items"][0]
        self.assertEqual(item["product_name"], "Pudim de Café")
        self.assertEqual(item["size"], "500g")
        self.assertEqual(item["quantity"], 1)
        self.assertEqual(item["price"], "12.50")
        self.assertEqual(item["subtotal"], "12.50")
        self.assertEqual(response.json()["items"][0]["subtotal"], "12.50")
        self.assertEqual(
            response.data["status_history"][0]["status"],
            "pendente",
        )
        self.assertNotIn("customer_name", response.data)

    @patch(
        "orders.models.generate_order_tracking_code",
        return_value="A1B2C3",
    )
    def test_tracking_code_stops_working_when_order_is_delivered(self, generate_code):
        order = Order.objects.create(
            customer_name="Cliente",
            customer_whatsapp="11999999999",
            delivery_method="retirada",
        )
        order.status = "entregue"
        order.save(update_fields=["status"])

        response = APIClient().get(
            "/api/orders/orders/track/",
            {"code": "A1B2C3"},
            secure=True,
        )

        self.assertEqual(response.status_code, 404)

    @patch(
        "orders.models.generate_order_tracking_code",
        side_effect=["A1B2C3", "A1B2C3"],
    )
    def test_tracking_code_can_be_reused_after_delivery(self, generate_code):
        delivered_order = Order.objects.create(
            customer_name="Cliente 1",
            customer_whatsapp="11999999999",
            delivery_method="retirada",
        )
        delivered_order.status = "entregue"
        delivered_order.save(update_fields=["status"])

        active_order = Order.objects.create(
            customer_name="Cliente 2",
            customer_whatsapp="11888888888",
            delivery_method="retirada",
        )

        self.assertEqual(active_order.tracking_code, "A1B2C3")
        self.assertEqual(generate_code.call_count, 2)
        response = APIClient().get(
            "/api/orders/orders/track/",
            {"code": active_order.tracking_code},
            secure=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "pendente")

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
