from decimal import Decimal
import django.db.models.deletion
from django.db import migrations, models
import django.utils.timezone

class Migration(migrations.Migration):
    dependencies = [
        ('bookings', '0001_initial'),
        ('orders', '0001_initial'),
    ]
    operations = [
        migrations.AddField(model_name='booking', name='booking_charge', field=models.DecimalField(decimal_places=2, default=Decimal('200.00'), max_digits=8)),
        migrations.AddField(model_name='booking', name='payment_status', field=models.CharField(choices=[('pending', 'Pending'), ('paid', 'Paid'), ('failed', 'Failed')], default='pending', max_length=10)),
        migrations.AddField(model_name='booking', name='paid_at', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='booking', name='payment_reference', field=models.CharField(blank=True, max_length=60)),
        migrations.CreateModel(name='OnlinePayment', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('booking_charge', models.DecimalField(decimal_places=2, default=Decimal('0.00'), max_digits=8)),
            ('food_amount', models.DecimalField(decimal_places=2, default=Decimal('0.00'), max_digits=10)),
            ('amount', models.DecimalField(decimal_places=2, max_digits=10)),
            ('status', models.CharField(choices=[('pending', 'Pending'), ('succeeded', 'Succeeded'), ('failed', 'Failed')], default='pending', max_length=10)),
            ('provider', models.CharField(default='demo', max_length=30)),
            ('transaction_reference', models.CharField(blank=True, max_length=80, null=True, unique=True)),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('paid_at', models.DateTimeField(blank=True, null=True)),
            ('booking', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name='online_payment', to='bookings.booking')),
        ], options={'ordering': ['-created_at']}),
    ]
