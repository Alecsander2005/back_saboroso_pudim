from rest_framework import (
    permissions,
    status,
    viewsets,
)
from rest_framework.decorators import action
from rest_framework.response import Response

from users.permissions import IsAdminUserType

from .models import Order, OrderStatusHistory
from .serializers import (
    OrderCreateSerializer,
    OrderSerializer,
    OrderTrackingSerializer,
    OrderAdminUpdateSerializer,
    OrderStatusHistorySerializer,
    OrderStatusUpdateSerializer
)  
from .viacep import lookup_cep


class OrderViewSet(
    viewsets.ModelViewSet
):

    queryset = (
        Order.objects
        .prefetch_related("items", "status_history")
        .select_related("user")
    )

    def get_serializer_class(self):

        if self.action == "create":
            return OrderCreateSerializer

        if self.action in (
            "update",
            "partial_update",
        ):
            return OrderAdminUpdateSerializer

        return OrderSerializer

    def get_permissions(self):

        if self.action in ("create", "lookup_cep", "track"):
            return [
                permissions.AllowAny()
            ]

        if self.action in (
            "list",
            "retrieve",
        ):
            return [
                permissions.IsAuthenticated()
            ]

        return [
            IsAdminUserType()
        ]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        response_serializer = OrderSerializer(
            serializer.instance,
            context=self.get_serializer_context(),
        )
        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=False,
        methods=["get"],
        url_path="cep",
        permission_classes=[permissions.AllowAny],
    )
    def lookup_cep(self, request):
        return Response(
            lookup_cep(request.query_params.get("cep", ""))
        )

    @action(
        detail=False,
        methods=["get"],
        url_path="track",
        permission_classes=[permissions.AllowAny],
    )
    def track(self, request):
        tracking_code = request.query_params.get("code", "").upper()
        if (
            len(tracking_code) != 6
            or not tracking_code.isascii()
            or not tracking_code.isalnum()
        ):
            return Response(
                {
                    "detail": (
                        "Informe um código de pedido válido com "
                        "6 caracteres alfanuméricos."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            order = (
                Order.objects
                .prefetch_related("items", "status_history")
                .exclude(status="entregue")
                .get(tracking_code=tracking_code)
            )
        except Order.DoesNotExist:
            return Response(
                {"detail": "Pedido não encontrado."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(OrderTrackingSerializer(order).data)

    def get_queryset(self):

        queryset = super().get_queryset()
        user = self.request.user

        if user.is_authenticated and user.tipo_usuario == "admin":
            return queryset

        if user.is_authenticated:
            return queryset.filter(user=user)

        return queryset.none()

    def perform_create(self, serializer):
        user = self.request.user if self.request.user.is_authenticated else None
        serializer.save(user=user)
    
    @action( detail = True, methods= ["patch"], url_path = "status")
    def update_status(self,request,pk=None):
        order = self.get_object()

        serializer = OrderStatusUpdateSerializer(
            data = request.data,
            context= {
                "order": order
            }
        )

        serializer.is_valid(
            raise_exception = True
        )

        new_status = serializer.validated_data["status"]

        order.status = new_status
        order.save(update_fields=["status", "updated_at"])

        OrderStatusHistory.objects.create(
            order=order,
            status=new_status,
            changed_by=request.user,
        )

        return Response(
            OrderSerializer(order, context={"request": request}).data
        )
    
    @action( detail = True, methods=["post"], url_path = "cancel")
    def cancel(self,request,pk=None):
        order = self.get_object()

        allowed_statuses = [
            "pendente",
            "confirmado"
        ]

        if order.status not in allowed_statuses:
            return Response(
                {
                    "detail":(
                        "este pedido não pode "
                        "mais ser cancelado."
                    )
                },
                status = 400
            )

        order.status = "cancelado"

        order.save(
            update_fields =[
                "status",
                "updated_at"
            ]
        )

        OrderStatusHistory.objects.create(
            order=order,
            status="cancelado",
            changed_by=request.user,
        )

        return Response(
            OrderSerializer(order, context={"request": request}).data
        )