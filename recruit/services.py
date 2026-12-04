"""Business rules are enforced here for both HTML forms and JSON requests."""
import re
from datetime import datetime, timedelta, timezone as datetime_timezone

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import DataError, IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .matching import match_score, normalize_skills
from .models import Application, Booking, Job, Slot, User


class DomainError(Exception):
    def __init__(self, status, message):
        self.status = status
        self.message = message
        super().__init__(message)


def require_role(user, role=None):
    if not user.is_authenticated:
        raise DomainError(401, 'Authentication required')
    if role and user.role != role:
        raise DomainError(403, 'Forbidden')


def get_object(model, pk, *, lock=False):
    try:
        query = model.objects.select_for_update() if lock else model.objects
        return query.get(pk=pk)
    except (model.DoesNotExist, ValueError, TypeError, OverflowError, DataError):
        raise DomainError(404, 'Not found') from None


def object_id(value, field):
    """Accept positive BigAutoField keys and their ASCII decimal form."""
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        digits = value.lstrip('0')
        if 0 < len(digits) <= 19:
            value = int(digits)
    if type(value) is not int or not 1 <= value <= 2**63 - 1:
        raise DomainError(400, f'{field} must be a positive integer ID')
    return value


def owned_job(user, job_id, *, lock=False):
    require_role(user, User.Role.EMPLOYER)
    job = get_object(Job, job_id, lock=lock)
    if job.employer_id != user.pk:
        raise DomainError(403, 'Forbidden')
    return job


def candidate_profile(user, target_id):
    require_role(user, User.Role.CANDIDATE)
    if target_id != user.pk:
        raise DomainError(403, 'Forbidden')
    target = get_object(User, target_id)
    if target.role != User.Role.CANDIDATE:
        raise DomainError(403, 'Forbidden')
    return target


def _valid_text(value):
    if not isinstance(value, str) or '\x00' in value:
        return False
    try:
        value.encode('utf-8')
    except UnicodeEncodeError:
        return False
    return True


def required_text(data, field, maximum, *, single_line=False):
    value = data.get(field, '')
    if not _valid_text(value) or not value.strip():
        raise DomainError(400, f'{field} is required')
    value = value.strip()
    if len(value) > maximum:
        raise DomainError(400, f'{field} is too long')
    # Single-line fields are edited in <input> controls, which drop line breaks.
    if single_line and ('\n' in value or '\r' in value):
        raise DomainError(400, f'{field} must be a single line')
    return value


def text_value(data, field, maximum=50000):
    value = data.get(field, '')
    if not _valid_text(value) or len(value) > maximum:
        raise DomainError(400, f'Invalid {field}')
    return value


def skills_value(data, field, existing=()):
    value = data.get(field, data.get('skills_text', []))
    if isinstance(value, str):
        value = value.split(',')
    # Lowercasing can expand a valid submitted skill (e.g. dotted capital I).
    # Its stored spelling remains valid on an edit even if it exceeds the input limit.
    if not isinstance(value, list) or len(value) > 100 or any(
        not _valid_text(item) or (len(item) > 100 and item not in existing) for item in value
    ):
        raise DomainError(400, 'Skills must be a list of short text values')
    return sorted(normalize_skills(value))


def _validation_error(error):
    raise DomainError(400, '; '.join(error.messages)) from None


def username_value(data):
    # Normalize before full_clean: AbstractBaseUser.clean otherwise expands the
    # name only after field-length validation, which can exceed PostgreSQL's limit.
    value = User.normalize_username(required_text(data, 'username', 150))
    if len(value) > User._meta.get_field('username').max_length:
        raise DomainError(400, 'username is too long after normalization')
    return value


def email_value(data):
    # Normalize before full_clean: lowercasing the domain can lengthen it
    # (e.g. U+0130), which would otherwise exceed the varchar(254) column.
    value = BaseUserManager.normalize_email(text_value(data, 'email', 254).strip())
    if len(value) > User._meta.get_field('email').max_length:
        raise DomainError(400, 'email is too long after normalization')
    return value


def register_user(data):
    role = data.get('role')
    if role not in User.Role.values:
        raise DomainError(400, 'Choose Candidate or Employer')
    user = User(
        username=username_value(data),
        display_name=required_text(data, 'display_name', 100, single_line=True),
        role=role,
        email=email_value(data),
    )
    password = data.get('password', '')
    if not _valid_text(password) or len(password) > 4096:
        raise DomainError(400, 'Invalid password')
    # The browser sign-in form is a single-line password input and cannot submit line breaks.
    if '\n' in password or '\r' in password:
        raise DomainError(400, 'Password must not contain line breaks')
    try:
        validate_password(password, user)
        user.set_password(password)
        user.full_clean()
        with transaction.atomic():
            user.save()
    except ValidationError as error:
        _validation_error(error)
    except IntegrityError:
        raise DomainError(409, 'Username already exists') from None
    return user


def update_candidate(user, target_id, data):
    target = candidate_profile(user, target_id)
    target.display_name = required_text(data, 'display_name', 100, single_line=True)
    target.skills = skills_value(data, 'skills', target.skills)
    target.resume = text_value(data, 'resume')
    target.save(update_fields=['display_name', 'skills', 'resume'])
    return target


def update_company(user, data):
    require_role(user, User.Role.EMPLOYER)
    user.company_name = required_text(data, 'company_name', 150, single_line=True)
    user.company_description = required_text(data, 'company_description', 50000)
    user.save(update_fields=['company_name', 'company_description'])
    return user


def create_job(user, data):
    require_role(user, User.Role.EMPLOYER)
    return Job.objects.create(
        employer=user,
        title=required_text(data, 'title', 180, single_line=True),
        description=required_text(data, 'description', 50000),
        required_skills=skills_value(data, 'required_skills'),
    )


def update_job(user, job_id, data):
    with transaction.atomic():
        job = owned_job(user, job_id, lock=True)
        job.title = required_text(data, 'title', 180, single_line=True)
        job.description = required_text(data, 'description', 50000)
        job.required_skills = skills_value(data, 'required_skills', job.required_skills)
        job.save(update_fields=['title', 'description', 'required_skills'])
        return job


def delete_job(user, job_id):
    try:
        with transaction.atomic():
            job = owned_job(user, job_id, lock=True)
            if job.applications.exists() or job.slots.exists():
                raise DomainError(409, 'Job has applications or interview slots')
            job.delete()
    except (ProtectedError, IntegrityError):
        raise DomainError(409, 'Job has applications or interview slots') from None


def ranked_jobs(candidate):
    require_role(candidate, User.Role.CANDIDATE)
    jobs = list(Job.objects.select_related('employer').all())
    for job in jobs:
        job.score = match_score(candidate.skills, job.required_skills)
    return sorted(jobs, key=lambda job: (-job.score, job.title.casefold(), job.pk))


def ranked_applicants(employer, job_id):
    job = owned_job(employer, job_id)
    applications = list(job.applications.select_related('candidate', 'job', 'job__employer', 'booking__slot'))
    for application in applications:
        application.score = match_score(application.candidate.skills, application.job.required_skills)
    return sorted(applications, key=lambda application: (-application.score, application.candidate.display_name.casefold(), application.candidate_id))


def apply_to_job(user, job_id):
    require_role(user, User.Role.CANDIDATE)
    try:
        with transaction.atomic():
            job = get_object(Job, job_id, lock=True)
            return Application.objects.create(candidate=user, job=job)
    except IntegrityError:
        raise DomainError(409, 'Already applied to this job') from None


def visible_application(user, application_id, *, lock=False):
    require_role(user)
    application = get_object(Application, application_id, lock=lock)
    if user.role == User.Role.CANDIDATE:
        allowed = application.candidate_id == user.pk
    else:
        allowed = application.job.employer_id == user.pk
    if not allowed:
        raise DomainError(403, 'Forbidden')
    return application


def set_application_status(user, application_id, status):
    require_role(user, User.Role.EMPLOYER)
    with transaction.atomic():
        application = visible_application(user, application_id, lock=True)
        if status not in Application.Status.values:
            raise DomainError(400, 'Invalid application status')
        application.status = status
        application.save(update_fields=['status'])
        return application


# Validate the original offset before Python normalizes impossible components.
_OFFSET_SUFFIX = re.compile(r'(?:Z|[+-][0-9]{2}(?::?[0-5][0-9](?::?[0-5][0-9])?)?)\Z')


def _datetime_value(value):
    if isinstance(value, str):
        if not _OFFSET_SUFFIX.search(value):
            raise DomainError(400, 'Use a date and time with a valid whole-second timezone offset')
        try:
            value = parse_datetime(value)
        except ValueError:
            value = None
    if not isinstance(value, datetime) or timezone.is_naive(value):
        raise DomainError(400, 'Use a date and time with an explicit timezone')
    # PostgreSQL rejects numeric UTC offsets with an absolute hour of 16 or more.
    offset = value.utcoffset()
    if offset.microseconds or abs(offset) >= timedelta(hours=16):
        raise DomainError(400, 'Date is outside the supported timezone range')
    try:
        # A valid ISO date can still overflow when converted from its offset to
        # database UTC or the UI timezone. Reject before it reaches persistence.
        value.astimezone(datetime_timezone.utc)
        value.astimezone(timezone.get_default_timezone())
    except (OverflowError, ValueError):
        raise DomainError(400, 'Date is outside the supported timezone range') from None
    return value


def create_slot(user, data):
    require_role(user, User.Role.EMPLOYER)
    job_id = data.get('job_id', data.get('job'))
    if isinstance(job_id, Job):
        job_id = job_id.pk
    job_id = object_id(job_id, 'job_id')
    with transaction.atomic():
        job = owned_job(user, job_id, lock=True)
        # A competing job update/delete can keep us waiting beyond the start.
        start, end = _datetime_value(data.get('start')), _datetime_value(data.get('end'))
        if start <= timezone.now() or end - start != timedelta(minutes=30):
            raise DomainError(400, 'Slots must be future appointments of exactly 30 minutes')
        return Slot.objects.create(employer=user, job=job, start=start, end=end)


def owned_slot(user, slot_id, *, lock=False):
    require_role(user, User.Role.EMPLOYER)
    slot = get_object(Slot, slot_id, lock=lock)
    if slot.employer_id != user.pk:
        raise DomainError(403, 'Forbidden')
    return slot


def delete_slot(user, slot_id):
    require_role(user, User.Role.EMPLOYER)
    try:
        with transaction.atomic():
            slot = owned_slot(user, slot_id, lock=True)
            if Booking.objects.filter(slot=slot).exists():
                raise DomainError(409, 'Booked slots cannot be deleted')
            slot.delete()
    except (ProtectedError, IntegrityError):
        raise DomainError(409, 'Booked slots cannot be deleted') from None


def available_slots(application):
    return Slot.objects.filter(
        employer_id=application.job.employer_id,
        start__gt=timezone.now(), booking__isnull=True,
    ).select_related('employer', 'job')


def book_slot(user, application_id, slot_id):
    require_role(user, User.Role.CANDIDATE)
    try:
        with transaction.atomic():
            # Lock in a consistent order. Status updates share the application lock;
            # slot deletion shares the slot lock. UNIQUE constraints are a second guard.
            application = get_object(Application, application_id, lock=True)
            if application.candidate_id != user.pk:
                raise DomainError(403, 'Forbidden')
            if application.status != Application.Status.INTERVIEWING:
                raise DomainError(409, 'Application must be Interviewing')
            if Booking.objects.filter(application=application).exists():
                raise DomainError(409, 'Application already has a booking')
            slot_id = object_id(slot_id, 'slot_id')
            slot = get_object(Slot, slot_id, lock=True)
            if slot.employer_id != application.job.employer_id:
                raise DomainError(403, 'Slot belongs to another employer')
            if Booking.objects.filter(slot=slot).exists():
                raise DomainError(409, 'Slot already booked')
            if slot.start <= timezone.now():
                raise DomainError(409, 'Slot is in the past')
            return Booking.objects.create(application=application, slot=slot)
    except IntegrityError:
        # A violated one-to-one slot constraint is a conflict, never a partial write.
        if Booking.objects.filter(slot_id=slot_id).exists():
            raise DomainError(409, 'Slot already booked') from None
        raise DomainError(409, 'Application already has a booking') from None
