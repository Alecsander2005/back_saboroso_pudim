import secrets

from django.db import migrations, models


def populate_tracking_codes(apps, schema_editor):
    Order = apps.get_model("orders", "Order")
    database = schema_editor.connection.alias
    used_codes = set()

    for order in Order.objects.using(database).only("pk").iterator():
        if len(used_codes) == 900000:
            raise RuntimeError("Não há códigos de rastreio de 6 dígitos disponíveis.")

        while True:
            code = str(secrets.randbelow(900000) + 100000)
            if code not in used_codes:
                used_codes.add(code)
                break

        Order.objects.using(database).filter(pk=order.pk).update(
            tracking_code=code
        )


class Migration(migrations.Migration):

    dependencies = [
        ("orders", "0008_order_address_cep"),
    ]

    operations = [
        migrations.AddField(
            model_name="order",
            name="tracking_code",
            field=models.CharField(
                editable=False,
                max_length=6,
                null=True,
                unique=True,
            ),
        ),
        migrations.RunPython(
            populate_tracking_codes,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="order",
            name="tracking_code",
            field=models.CharField(
                editable=False,
                max_length=6,
                unique=True,
            ),
        ),
    ]
