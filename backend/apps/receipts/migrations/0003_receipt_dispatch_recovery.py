from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("receipts", "0002_receipt_review")]

    operations = [
        migrations.AddField(
            model_name="receiptupload",
            name="last_queued_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="receiptupload",
            name="processing_started_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
