from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("waitlist", "0001_initial"),
    ]

    operations = [
        migrations.RemoveField(model_name="signup", name="card"),
        migrations.RemoveField(model_name="signup", name="city"),
        migrations.AddField(
            model_name="signup",
            name="status",
            field=models.CharField(
                choices=[("student", "Élève actuel"), ("alumni", "Ancien élève"), ("other", "Autre")],
                default="other",
                max_length=10,
                verbose_name="ton statut",
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="signup",
            name="promo",
            field=models.CharField(blank=True, default="", max_length=80, verbose_name="ta promo ou ta classe"),
            preserve_default=False,
        ),
    ]
