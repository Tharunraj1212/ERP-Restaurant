from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [('backoffice', '0001_initial')]
    operations = [
        migrations.CreateModel(name='DemoDataRun', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('key', models.CharField(max_length=80, unique=True)),
            ('description', models.CharField(max_length=200)),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('records_created', models.PositiveIntegerField(default=0)),
        ]),
    ]
