from django.db import migrations, models


class Migration(migrations.Migration):
    """
    parent_summary: text -> JSON.

    Done as remove + add rather than AlterField: Postgres can't cast the
    existing empty strings ("") to JSON, so an in-place change would fail on
    production data. The column has never held real content, so nothing is lost.
    """

    dependencies = [("tutor", "0001_initial")]

    operations = [
        migrations.RemoveField(model_name="session", name="parent_summary"),
        migrations.AddField(
            model_name="session",
            name="parent_summary",
            field=models.JSONField(blank=True, null=True),
        ),
    ]
