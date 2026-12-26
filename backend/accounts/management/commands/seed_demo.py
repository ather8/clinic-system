"""
Demo data with made-up people. Safe to run again: it restores the demo logins
and tops up upcoming appointments.

    python manage.py seed_demo
"""
import random
from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from appointments.models import Appointment
from billing.models import Invoice, InvoiceLineItem
from notifications.models import Notification
from patients.models import Patient

# Public demo logins (listed in the README). No admin account is created here.
LOGINS = [
    ('reception', 'reception123', User.Role.RECEPTIONIST, 'Rana', 'Adel'),
    ('doctor', 'doctor123', User.Role.DOCTOR, 'Omar', 'Nabil'),
    ('patient', 'patient123', User.Role.PATIENT, 'Sara', 'Demo'),
]
NAMES = [
    ('Sara', 'Demo'), ('Adam', 'Sample'), ('Laila', 'Example'), ('Youssef', 'Test'),
    ('Mona', 'Placeholder'), ('Karim', 'Mock'), ('Nour', 'Fictional'), ('Hadi', 'Specimen'),
]
VISITS = [
    ('General Medicine', 'Annual check-up'), ('Cardiology', 'Blood pressure follow-up'),
    ('Dermatology', 'Skin rash'), ('ENT', 'Sore throat'), ('Orthopedics', 'Knee pain'),
]


class Command(BaseCommand):
    help = 'Create demo logins and made-up clinic data.'

    @transaction.atomic
    def handle(self, *args, **options):
        rng = random.Random(7)
        users = {}
        for username, password, role, first, last in LOGINS:
            user, _ = User.objects.get_or_create(username=username)
            user.role, user.first_name, user.last_name = role, first, last
            user.email, user.is_active = f'{username}@example.com', True
            user.set_password(password)
            user.save()
            users[username] = user

        patients = []
        for i, (first, last) in enumerate(NAMES):
            patient, _ = Patient.objects.get_or_create(
                first_name=first, last_name=last,
                defaults={
                    'date_of_birth': date(1960 + i * 5, i + 1, 10),
                    'phone_number': f'000-000-{i:04d}',
                    'blood_type': rng.choice(['A+', 'B+', 'O+', 'AB+']),
                },
            )
            patients.append(patient)
        patients[0].user = users['patient']
        patients[0].save()

        today = timezone.now().replace(hour=9, minute=0, second=0, microsecond=0)
        added = 0
        for offset in range(-7, 15):
            day = today + timedelta(days=offset)
            if Appointment.objects.filter(scheduled_at__date=day.date()).exists():
                continue
            for slot in range(3):
                department, reason = rng.choice(VISITS)
                Appointment.objects.create(
                    patient=patients[(offset + slot) % len(patients)],
                    doctor=users['doctor'],
                    department=department,
                    reason=reason,
                    scheduled_at=day + timedelta(hours=slot * 2),
                    status=Appointment.Status.COMPLETED if offset < 0 else Appointment.Status.SCHEDULED,
                )
                added += 1

        if not Invoice.objects.exists():
            for i, patient in enumerate(patients):
                invoice = Invoice.objects.create(patient=patient, created_by=users['reception'])
                InvoiceLineItem.objects.create(
                    invoice=invoice, description='Consultation', quantity=1, unit_price=40 + i * 5,
                )
                if i % 2 == 0:
                    invoice.mark_paid()

        for user in users.values():
            Notification.objects.get_or_create(
                recipient=user, title='Welcome to the demo',
                defaults={'message': 'All names and records here are made up.'},
            )

        self.stdout.write(self.style.SUCCESS(
            f'Demo data ready: {len(patients)} patients, {added} new appointments.'
        ))
