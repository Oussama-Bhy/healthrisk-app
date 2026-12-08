import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='ScreeningEvaluation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('reference', models.CharField(blank=True, max_length=20)),
                ('inputs', models.JSONField(default=dict)),
                ('heart_percent', models.FloatField(blank=True, null=True)),
                ('heart_level', models.CharField(blank=True, max_length=10)),
                ('diabetes_percent', models.FloatField(blank=True, null=True)),
                ('diabetes_level', models.CharField(blank=True, max_length=10)),
                ('factors', models.JSONField(blank=True, default=dict)),
                ('decision', models.CharField(choices=[('pending', 'À décider'), ('none', 'Aucune action particulière'), ('lifestyle', 'Conseils hygiéno-diététiques'), ('exams', 'Examens complémentaires prescrits'), ('referral', 'Orientation vers un spécialiste')], default='pending', max_length=12)),
                ('follow_up_date', models.DateField(blank=True, null=True)),
                ('doctor', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='screening_evaluations', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-created_at'],
            },
        ),
    ]
