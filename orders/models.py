import secrets

from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.db.models import Q


def generate_order_tracking_code():
    characters = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    return "".join(secrets.choice(characters) for _ in range(6))


class Order(models.Model):
    STATUS_CHOICES = [
        ("pendente", "Pendente"),
        ("confirmado", "Confirmado"),
        ("preparando", "Preparando"),
        ("pronto", "Pronto para entrega/retirada"),
        ("entregue", "Entregue/Retirado"),
        ("cancelado", "Cancelado"),
        ("saiu_entrega", "Saiu para entrega"),
    ]

    DELIVERY_METHOD_CHOICES = [
        ("entrega", "Entrega"),
        ("retirada", "Retirada"),
    ]

    STATUS_FLOW = {
        "pendente": ["confirmado", "preparando", "pronto", "entregue", "cancelado", "saiu_entrega"],
        "confirmado": ["preparando", "pronto", "entregue", "cancelado", "saiu_entrega"],
        "preparando": ["pronto", "entregue", "cancelado", "saiu_entrega"],
        "pronto": ["entregue", "cancelado", "saiu_entrega"],
        "saiu_entrega": ["entregue", "cancelado"],
        "entregue": ["cancelado"],
        "cancelado": [],
    }

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete = models.CASCADE,
        null = True,
        blank = True
        )

    tracking_code = models.CharField(
        max_length=6,
        editable=False,
    )

    customer_name = models.CharField(
        max_length=255
    )

    customer_email = models.EmailField(
        blank=True
    )

    customer_whatsapp = models.CharField(
        max_length=30
    )

    delivery_date = models.DateField(
        null=True,
        blank=True
    )

    delivery_method = models.CharField(
        max_length=20,
        choices=DELIVERY_METHOD_CHOICES
    )

    address = models.TextField(
        blank=True
    )

    address_cep = models.CharField(
        max_length=9,
        blank=True
    )

    address_rua = models.CharField(
        max_length=255,
        blank=True
    )

    address_bairro = models.CharField(
        max_length=255,
        blank=True
    )

    address_numero = models.CharField(
        max_length=30,
        blank=True
    )

    address_complemento = models.CharField(
        max_length=255,
        blank=True
    )

    address_referencia = models.CharField(
        max_length=255,
        blank=True
    )

    total = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    delivery_fee = models.DecimalField(
        max_digits= 10,
        decimal_places= 2,
        default = 0 
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pendente"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Pedido"
        verbose_name_plural = "Pedidos"
        constraints = [
            models.UniqueConstraint(
                fields=["tracking_code"],
                condition=~Q(status="entregue"),
                name="unique_active_order_tracking_code",
            )
        ]

    def save(self, *args, **kwargs):
        if self.tracking_code:
            return super().save(*args, **kwargs)

        for _ in range(10):
            self.tracking_code = generate_order_tracking_code()
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError:
                if not Order.objects.filter(
                    tracking_code=self.tracking_code
                    ).exclude(status="entregue").exists():
                    raise

        self.tracking_code = ""
        raise RuntimeError("Não foi possível gerar um código único para o pedido.")

    def __str__(self):
        return f"Pedido #{self.tracking_code} - {self.customer_name}"

class OrderStatusHistory(models.Model):
    
    order = models.ForeignKey(
        Order,
        on_delete = models.CASCADE,
        related_name="status_history"
    )

    status = models.CharField(
        max_length=30,
        choices = Order.STATUS_CHOICES,
    )

    changed_by = models.ForeignKey(
        "users.User",
        on_delete = models.SET_NULL,
        null = True,
        blank = True,
        related_name = "Order_status_changes"
    )

    created_at = models.DateTimeField(
        auto_now_add = True
    )

    class Meta:
        ordering = ["created_at"]

    def __str__ ( self):
        return (
            f"pedido #{self.order_id} - "
            f"{self.status}"
        )


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items"
    )

    product = models.ForeignKey(
        "products.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_items"
    )

    product_name = models.CharField(
        max_length=255
    )

    size = models.CharField(
        max_length=100
    )

    quantity = models.PositiveIntegerField(
        default=1
    )

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        verbose_name = "Item do pedido"
        verbose_name_plural = "Itens do pedido"

    @property
    def subtotal(self):
        return self.price * self.quantity

    def __str__(self):
        return f"{self.product_name} - {self.size}"