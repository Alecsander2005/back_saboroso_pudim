from rest_framework import serializers

from .models import StoreSettings


class StoreSettingsSerializer(
    serializers.ModelSerializer
):

    class Meta:
        model = StoreSettings

        fields = [
            "id",
            "name",
            "phone",
            "whatsapp",
            "address",
            "taxa_entrega",
            "pedido_minimo",
            "loja_aberta",
            "horario_abertura",
            "horario_fechamento",
            "periodo_fechamento_inicio",
            "periodo_fechamento_fim",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "updated_at",
        ]

    def validate_taxa_entrega(self, value):

        if value < 0:
            raise serializers.ValidationError(
                "A taxa de entrega não pode ser negativa."
            )

        return value

    def validate(self, attrs):
        inicio = attrs.get(
            "periodo_fechamento_inicio",
            getattr(self.instance, "periodo_fechamento_inicio", None),
        )
        fim = attrs.get(
            "periodo_fechamento_fim",
            getattr(self.instance, "periodo_fechamento_fim", None),
        )

        if (inicio is None) != (fim is None):
            raise serializers.ValidationError({
                "periodo_fechamento_fim": (
                    "Informe as duas datas do período de pausa "
                    "ou deixe ambas vazias."
                )
            })

        if inicio and fim and inicio > fim:
            raise serializers.ValidationError({
                "periodo_fechamento_fim": (
                    "A data final deve ser igual ou posterior "
                    "à data inicial."
                )
            })

        return attrs

    def validate_pedido_minimo(self, value):

        if value < 0:
            raise serializers.ValidationError(
                "O pedido mínimo não pode ser negativo."
            )

        return value