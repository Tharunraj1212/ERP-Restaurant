from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator as V
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        ('accounts', '0003_add_hr_role'),
        ('inventory', '0002_initial'),
        ('suppliers', '0001_initial'),
    ]
    operations = [
        migrations.CreateModel(name='PurchaseRequest', options={'ordering': ['-id']}, fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('quantity', models.DecimalField(decimal_places=3, max_digits=10, validators=[V(Decimal('0.001'))])),
            ('unit_cost', models.DecimalField(decimal_places=2, max_digits=10, validators=[V(Decimal('0.01'))])),
            ('note', models.CharField(max_length=150, blank=True)),
            ('status', models.CharField(choices=[('requested', 'Requested'), ('approved', 'Approved'), ('rejected', 'Rejected'), ('ordered', 'Ordered'), ('received', 'Received'), ('cancelled', 'Cancelled')], max_length=10, default='requested')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('supplier', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='+', to='suppliers.supplier')),
            ('item', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='+', to='inventory.item')),
            ('requested_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='+', to=settings.AUTH_USER_MODEL)),
            ('decided_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, blank=True, null=True, related_name='+', to=settings.AUTH_USER_MODEL)),
            ('purchase', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, blank=True, null=True, related_name='+', to='suppliers.purchase')),
        ]),
        migrations.CreateModel(name='Waste', options={'ordering': ['-id']}, fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('category', models.CharField(choices=[('food', 'Food waste'), ('expired', 'Expired ingredient'), ('spoiled', 'Spoiled food')], max_length=7)),
            ('quantity', models.DecimalField(decimal_places=3, max_digits=10, validators=[V(Decimal('0.001'))])),
            ('reason', models.CharField(max_length=150)),
            ('unit_cost', models.DecimalField('unit cost (blank = last purchase price)', decimal_places=2, default=0, max_digits=10, validators=[V(0)], blank=True)),
            ('cost', models.DecimalField(decimal_places=2, default=0, max_digits=10, validators=[V(0)], editable=False)),
            ('date', models.DateField(default=django.utils.timezone.localdate, editable=False)),
            ('item', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='+', to='inventory.item')),
            ('recorded_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='+', to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name='Employee', options={'ordering': ['name']}, fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('name', models.CharField(max_length=100)),
            ('date_of_birth', models.DateField(blank=True, null=True)),
            ('phone', models.CharField(max_length=15)),
            ('email', models.EmailField(blank=True, max_length=254)),
            ('address', models.TextField(blank=True)),
            ('department', models.CharField(max_length=60)),
            ('designation', models.CharField(max_length=60)),
            ('joined', models.DateField(default=django.utils.timezone.localdate, verbose_name='joining date')),
            ('status', models.CharField(choices=[('active', 'Active'), ('inactive', 'Inactive'), ('left', 'Left')], max_length=8, default='active')),
            ('basic', models.DecimalField('basic salary (monthly)', decimal_places=2, default=0, max_digits=10, validators=[V(0)])),
            ('allowances', models.DecimalField(decimal_places=2, default=0, max_digits=10, validators=[V(0)])),
            ('deductions', models.DecimalField(decimal_places=2, default=0, max_digits=10, validators=[V(0)])),
            ('overtime_rate', models.DecimalField('overtime pay per hour', decimal_places=2, default=0, max_digits=10, validators=[V(0)])),
            ('user', models.OneToOneField(on_delete=django.db.models.deletion.SET_NULL, blank=True, null=True, related_name='+', to=settings.AUTH_USER_MODEL, verbose_name='login account')),
        ]),
        migrations.CreateModel(name='Attendance', options={'ordering': ['-date', 'employee__name']}, fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('date', models.DateField(default=django.utils.timezone.localdate)),
            ('status', models.CharField(choices=[('present', 'Present'), ('absent', 'Absent'), ('leave', 'Leave')], max_length=7, default='present')),
            ('check_in', models.TimeField(blank=True, null=True)),
            ('check_out', models.TimeField(blank=True, null=True)),
            ('overtime_hours', models.DecimalField(decimal_places=2, default=0, max_digits=4, validators=[V(0)])),
            ('employee', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='attendance', to='backoffice.employee')),
        ]),
        migrations.CreateModel(name='Leave', options={'ordering': ['-start']}, fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('start', models.DateField()),
            ('end', models.DateField()),
            ('reason', models.CharField(max_length=150)),
            ('status', models.CharField(choices=[('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')], max_length=8, default='pending')),
            ('employee', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='leaves', to='backoffice.employee')),
        ]),
        migrations.CreateModel(name='Salary', options={'ordering': ['-month', 'employee__name']}, fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('month', models.DateField()),
            ('basic', models.DecimalField(decimal_places=2, default=0, max_digits=10, validators=[V(0)])),
            ('allowances', models.DecimalField(decimal_places=2, default=0, max_digits=10, validators=[V(0)])),
            ('deductions', models.DecimalField(decimal_places=2, default=0, max_digits=10, validators=[V(0)])),
            ('overtime_pay', models.DecimalField(decimal_places=2, default=0, max_digits=10, validators=[V(0)])),
            ('absent_deduction', models.DecimalField(decimal_places=2, default=0, max_digits=10, validators=[V(0)])),
            ('net', models.DecimalField(decimal_places=2, default=0, max_digits=10, validators=[V(0)])),
            ('paid_on', models.DateField(blank=True, null=True)),
            ('method', models.CharField(max_length=20, blank=True)),
            ('reference', models.CharField(max_length=60, blank=True)),
            ('employee', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='salaries', to='backoffice.employee')),
        ]),
        migrations.AddConstraint(model_name='attendance', constraint=models.UniqueConstraint(fields=['employee', 'date'], name='unique_attendance_day')),
        migrations.AddConstraint(model_name='salary', constraint=models.UniqueConstraint(fields=['employee', 'month'], name='unique_salary_month')),
    ]
