import django.db.models.deletion
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ('bookings', '0002_online_booking_payment'),
        ('orders', '0001_initial'),
    ]
    operations = [
        migrations.AddField(model_name='order', name='source', field=models.CharField(choices=[('staff', 'Staff'), ('online', 'Online')], default='staff', max_length=10)),
        migrations.AddField(model_name='order', name='scheduled_for', field=models.DateTimeField(blank=True, help_text='Requested serving time for online pre-orders.', null=True)),
        migrations.AddField(model_name='order', name='prep_minutes', field=models.PositiveSmallIntegerField(default=30, help_text='Estimated kitchen preparation minutes.')),
        migrations.AddField(model_name='order', name='booking', field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='food_orders', to='bookings.booking')),
    ]
