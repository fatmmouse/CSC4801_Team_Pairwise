from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q


class User(AbstractUser):
    class Role(models.TextChoices):
        CANDIDATE = 'Candidate', 'Candidate'
        EMPLOYER = 'Employer', 'Employer'

    role = models.CharField(max_length=16, choices=Role.choices)
    display_name = models.CharField(max_length=100)
    skills = models.JSONField(default=list, blank=True)
    resume = models.TextField(blank=True)
    company_name = models.CharField(max_length=150, blank=True)
    company_description = models.TextField(blank=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(role__in=['Candidate', 'Employer']), name='valid_user_role')]

    def __str__(self):
        return self.display_name or self.username


class Job(models.Model):
    employer = models.ForeignKey(User, on_delete=models.PROTECT, related_name='jobs')
    title = models.CharField(max_length=180)
    description = models.TextField()
    required_skills = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class Application(models.Model):
    class Status(models.TextChoices):
        PENDING = 'Pending', 'Pending'
        INTERVIEWING = 'Interviewing', 'Interviewing'
        REJECTED = 'Rejected', 'Rejected'
        ACCEPTED = 'Accepted', 'Accepted'

    candidate = models.ForeignKey(User, on_delete=models.PROTECT, related_name='applications')
    job = models.ForeignKey(Job, on_delete=models.PROTECT, related_name='applications')
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['candidate', 'job'], name='unique_candidate_job'),
            models.CheckConstraint(condition=Q(status__in=['Pending', 'Interviewing', 'Rejected', 'Accepted']), name='valid_application_status'),
        ]


class Slot(models.Model):
    employer = models.ForeignKey(User, on_delete=models.PROTECT, related_name='slots')
    job = models.ForeignKey(Job, on_delete=models.PROTECT, related_name='slots')
    start = models.DateTimeField()
    end = models.DateTimeField()

    class Meta:
        ordering = ['start', 'id']
        constraints = [models.CheckConstraint(condition=Q(end__gt=models.F('start')), name='positive_slot_duration')]


class Booking(models.Model):
    application = models.OneToOneField(Application, on_delete=models.PROTECT, related_name='booking')
    slot = models.OneToOneField(Slot, on_delete=models.PROTECT, related_name='booking')
    created_at = models.DateTimeField(auto_now_add=True)
