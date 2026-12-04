import django.db.models
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("orders", "0009_order_tracking_code"),
    ]

    operations = [
        migrations.AlterField(
            model_name="order",
            name="tracking_code",
            field=models.CharField(
                editable=False,
                max_length=6,
            ),
        ),
        migrations.AddConstraint(
            model_name="order",
            constraint=models.UniqueConstraint(
                condition=~django.db.models.Q(status="entregue"),
                fields=("tracking_code",),
                name="unique_active_order_tracking_code",
            ),
        ),
    ]
