import json
from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods, require_POST

from . import services
from .forms import CandidateForm, CompanyForm, JobForm, LoginForm, RegisterForm, SlotForm
from .models import Application, Booking, Job, Slot, User


def html_endpoint(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except services.DomainError as error:
            if error.status == 401:
                return redirect('login')
            return render(request, 'recruit/error.html', {'error': error.message, 'status': error.status, 'page_title': 'Request could not be completed'}, status=error.status)
    return wrapped


def _form_result(request, form, action, target, template, context):
    if request.method == 'POST' and form.is_valid():
        try:
            action(form.cleaned_data)
        except services.DomainError as error:
            if error.status in (400, 409):
                form.add_error(None, error.message)
                return render(request, template, dict(context, form=form), status=error.status)
            raise
        messages.success(request, 'Changes saved.')
        return redirect(target)
    return render(request, template, dict(context, form=form), status=400 if request.method == 'POST' else 200)


@ensure_csrf_cookie
def home(request):
    return render(request, 'recruit/landing.html', {'page_title': 'Pairwise — a clearer next step'})


@require_http_methods(['GET', 'POST'])
def register(request):
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            user = services.register_user(form.cleaned_data)
        except services.DomainError as error:
            form.add_error(None, error.message)
        else:
            auth_login(request, user)
            return redirect('dashboard')
    return render(request, 'recruit/auth.html', {'form': form, 'mode': 'register', 'heading': 'Create your account', 'page_title': 'Join Pairwise'}, status=400 if request.method == 'POST' else 200)


@ensure_csrf_cookie
@require_http_methods(['GET', 'POST'])
def login(request):
    form = LoginForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        auth_login(request, form.get_user())
        return redirect('dashboard')
    return render(request, 'recruit/auth.html', {'form': form, 'mode': 'login', 'heading': 'Welcome back', 'page_title': 'Sign in'}, status=400 if request.method == 'POST' else 200)


@require_POST
def logout(request):
    auth_logout(request)
    return redirect('home')


@html_endpoint
def dashboard(request):
    services.require_role(request.user)
    if request.user.role == User.Role.CANDIDATE:
        jobs = services.ranked_jobs(request.user)
        applications = list(request.user.applications.select_related('job__employer', 'booking__slot'))
    else:
        jobs = request.user.jobs.annotate(applicant_count=Count('applications')).order_by('-id')
        applications = Application.objects.filter(job__employer=request.user).select_related('job', 'candidate', 'booking__slot').order_by('-id')
    return render(request, 'recruit/dashboard.html', {'jobs': jobs, 'applications': applications, 'page_title': 'Your workspace'})


@html_endpoint
@require_http_methods(['GET', 'POST'])
def profile(request, pk=None):
    services.require_role(request.user, User.Role.CANDIDATE)
    if pk is None:
        return redirect('profile', pk=request.user.pk)
    target = services.candidate_profile(request.user, pk)
    form = CandidateForm(request.POST or None, initial={'display_name': target.display_name, 'skills_text': target.skills, 'resume': target.resume})
    return _form_result(request, form, lambda data: services.update_candidate(request.user, pk, data), reverse('profile', args=[pk]), 'recruit/profile.html', {'target': target, 'page_title': 'Your profile'})


@html_endpoint
@require_http_methods(['GET', 'POST'])
def company(request):
    services.require_role(request.user, User.Role.EMPLOYER)
    form = CompanyForm(request.POST or None, initial={'company_name': request.user.company_name, 'company_description': request.user.company_description})
    return _form_result(request, form, lambda data: services.update_company(request.user, data), 'company', 'recruit/company.html', {'page_title': 'Company profile'})


@html_endpoint
@require_http_methods(['GET', 'POST'])
def job_create(request):
    services.require_role(request.user, User.Role.EMPLOYER)
    form = JobForm(request.POST or None)
    return _form_result(request, form, lambda data: services.create_job(request.user, data), 'dashboard', 'recruit/job_form.html', {'page_title': 'Publish a new role', 'heading': 'Publish a new role'})


@html_endpoint
def job_detail(request, pk):
    services.require_role(request.user)
    job = services.get_object(Job, pk)
    applicants = []
    has_applied = False
    if request.user.role == User.Role.EMPLOYER:
        applicants = services.ranked_applicants(request.user, pk)
        if applicants:
            # #35: render the header from the same SELECT that produced the rows and
            # scores (as the JSON endpoint does for #17), so a concurrent edit can
            # never pair an old header with new skills or scores.
            job = applicants[0].job
    else:
        job.score = services.match_score(request.user.skills, job.required_skills)
        has_applied = Application.objects.filter(candidate=request.user, job=job).exists()
    return render(request, 'recruit/job_detail.html', {'job': job, 'applicants': applicants, 'has_applied': has_applied, 'statuses': Application.Status.choices, 'page_title': job.title})


@html_endpoint
@require_http_methods(['GET', 'POST'])
def job_edit(request, pk):
    job = services.owned_job(request.user, pk)
    form = JobForm(request.POST or None, initial={'title': job.title, 'description': job.description, 'skills_text': job.required_skills})
    return _form_result(request, form, lambda data: services.update_job(request.user, pk, data), reverse('job-detail', args=[pk]), 'recruit/job_form.html', {'job': job, 'page_title': 'Edit role', 'heading': 'Edit role'})


@html_endpoint
@require_POST
def job_delete(request, pk):
    services.delete_job(request.user, pk)
    messages.success(request, 'Role deleted.')
    return redirect('dashboard')


@html_endpoint
@require_POST
def job_apply(request, pk):
    application = services.apply_to_job(request.user, pk)
    messages.success(request, 'Application sent. Your status is Pending.')
    return redirect('application-detail', pk=application.pk)


@html_endpoint
def applications(request):
    services.require_role(request.user)
    query = Application.objects.select_related('candidate', 'job__employer', 'booking__slot')
    query = query.filter(candidate=request.user) if request.user.role == User.Role.CANDIDATE else query.filter(job__employer=request.user)
    return render(request, 'recruit/applications.html', {'applications': query.order_by('-id'), 'page_title': 'Applications'})


@html_endpoint
def application_detail(request, pk):
    application = services.visible_application(request.user, pk)
    booking = Booking.objects.filter(application=application).select_related('slot').first()
    slots = services.available_slots(application) if request.user.role == User.Role.CANDIDATE and application.status == Application.Status.INTERVIEWING and not booking else []
    return render(request, 'recruit/application_detail.html', {'application': application, 'booking': booking, 'available_slots': slots, 'statuses': Application.Status.choices, 'page_title': 'Application details'})


@html_endpoint
@require_POST
def application_status(request, pk):
    services.set_application_status(request.user, pk, request.POST.get('status'))
    messages.success(request, 'Application status updated.')
    return redirect('application-detail', pk=pk)


@html_endpoint
@require_http_methods(['GET', 'POST'])
def slots(request):
    services.require_role(request.user, User.Role.EMPLOYER)
    if request.method == 'POST':
        job_id = services.object_id(request.POST.get('job'), 'job')
        services.owned_job(request.user, job_id)
    form = SlotForm(request.POST or None, employer=request.user)
    return _form_result(request, form, lambda data: services.create_slot(request.user, data), 'slots', 'recruit/slots.html', {'slots': request.user.slots.select_related('job', 'booking').all(), 'page_title': 'Interview availability'})


@html_endpoint
@require_POST
def slot_delete(request, pk):
    services.delete_slot(request.user, pk)
    messages.success(request, 'Availability deleted.')
    return redirect('slots')


@html_endpoint
@require_POST
def book(request, pk):
    services.book_slot(request.user, pk, request.POST.get('slot_id'))
    messages.success(request, 'Your interview is booked.')
    return redirect('application-detail', pk=pk)


def _user_data(user, private=False):
    result = {'id': user.pk, 'username': user.username, 'display_name': user.display_name, 'role': user.role, 'skills': user.skills, 'company_name': user.company_name, 'company_description': user.company_description}
    if private:
        result['resume'] = user.resume
    return result


def _job_data(job):
    result = {'id': job.pk, 'employer_id': job.employer_id, 'company_name': job.employer.company_name, 'title': job.title, 'description': job.description, 'required_skills': job.required_skills}
    if hasattr(job, 'score'):
        result['score'] = job.score
    return result


def _slot_data(slot):
    display_timezone = timezone.get_default_timezone()
    return {
        'id': slot.pk,
        'employer_id': slot.employer_id,
        'job_id': slot.job_id,
        'start': timezone.localtime(slot.start, display_timezone).isoformat(),
        'end': timezone.localtime(slot.end, display_timezone).isoformat(),
        'timezone': 'Asia/Shanghai (UTC+08:00)',
        'booked': Booking.objects.filter(slot=slot).exists(),
    }


def _booking_data(booking):
    return {'id': booking.pk, 'application_id': booking.application_id, 'slot': _slot_data(booking.slot)}


def _application_data(application):
    booking = getattr(application, 'booking', None)
    result = {'id': application.pk, 'candidate': _user_data(application.candidate), 'job': _job_data(application.job), 'status': application.status, 'booking': _booking_data(booking) if booking else None}
    if hasattr(application, 'score'):
        result['score'] = application.score
    return result


def _job_access(user, pk):
    if user.role == User.Role.EMPLOYER:
        return services.owned_job(user, pk)
    return services.get_object(Job, pk)


def api_endpoint(methods, *, role=None, write_role=None, target=None):
    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.method not in methods:
                return JsonResponse({'error': 'Method not allowed'}, status=405)
            try:
                data = {}
                if request.body:
                    # Permission decisions available from the URL must precede body validation.
                    if role or (write_role and request.method != 'GET'):
                        services.require_role(request.user, role or write_role)
                    if target:
                        target(request.user, kwargs['pk'])
                    try:
                        data = json.loads(request.body)
                    except (ValueError, UnicodeDecodeError, RecursionError):
                        raise services.DomainError(400, 'Invalid JSON') from None
                    if not isinstance(data, dict):
                        raise services.DomainError(400, 'JSON body must be an object')
                return view(request, data, *args, **kwargs)
            except services.DomainError as error:
                return JsonResponse({'error': error.message}, status=error.status)
        return wrapped
    return decorator


@ensure_csrf_cookie
@api_endpoint(['GET'])
def api_csrf(request, data):
    from django.middleware.csrf import get_token
    return JsonResponse({'csrfToken': get_token(request)})


@api_endpoint(['POST'])
def api_register(request, data):
    user = services.register_user(data)
    auth_login(request, user)
    return JsonResponse({'user': _user_data(user)}, status=201)


@api_endpoint(['POST'])
def api_login(request, data):
    username, password = data.get('username'), data.get('password')
    if not isinstance(username, str) or not isinstance(password, str):
        raise services.DomainError(400, 'Username and password are required')
    username = services.username_value(data)
    password = services.text_value(data, 'password', 4096)
    user = authenticate(request, username=username, password=password)
    if user is None:
        raise services.DomainError(401, 'Invalid username or password')
    auth_login(request, user)
    return JsonResponse({'user': _user_data(user)})


@api_endpoint(['POST'])
def api_logout(request, data):
    services.require_role(request.user)
    auth_logout(request)
    return JsonResponse({'ok': True})


@api_endpoint(['GET'])
def api_me(request, data):
    services.require_role(request.user)
    return JsonResponse({'user': _user_data(request.user, private=request.user.role == User.Role.CANDIDATE)})


@api_endpoint(['GET', 'POST'], target=services.candidate_profile)
def api_candidate(request, data, pk):
    user = services.candidate_profile(request.user, pk) if request.method == 'GET' else services.update_candidate(request.user, pk, data)
    return JsonResponse({'user': _user_data(user, private=True)})


@api_endpoint(['GET', 'POST'], role=User.Role.EMPLOYER)
def api_company(request, data):
    services.require_role(request.user, User.Role.EMPLOYER)
    user = request.user if request.method == 'GET' else services.update_company(request.user, data)
    return JsonResponse({'user': _user_data(user)})


@api_endpoint(['GET', 'POST'], write_role=User.Role.EMPLOYER)
def api_jobs(request, data):
    services.require_role(request.user)
    if request.method == 'POST':
        return JsonResponse({'job': _job_data(services.create_job(request.user, data))}, status=201)
    jobs = services.ranked_jobs(request.user) if request.user.role == User.Role.CANDIDATE else request.user.jobs.select_related('employer').order_by('id')
    return JsonResponse({'jobs': [_job_data(job) for job in jobs]})


@api_endpoint(['GET', 'POST', 'DELETE'], write_role=User.Role.EMPLOYER, target=_job_access)
def api_job(request, data, pk):
    services.require_role(request.user)
    if request.method == 'DELETE':
        services.delete_job(request.user, pk)
        return JsonResponse({'ok': True})
    if request.method == 'POST':
        return JsonResponse({'job': _job_data(services.update_job(request.user, pk, data))})
    job = services.get_object(Job, pk)
    if request.user.role == User.Role.EMPLOYER:
        services.owned_job(request.user, pk)
    else:
        job.score = services.match_score(request.user.skills, job.required_skills)
    return JsonResponse({'job': _job_data(job)})


@api_endpoint(['POST'], role=User.Role.CANDIDATE, target=_job_access)
def api_apply(request, data, pk):
    return JsonResponse({'application': _application_data(services.apply_to_job(request.user, pk))}, status=201)


@api_endpoint(['GET'], target=services.owned_job)
def api_applicants(request, data, pk):
    return JsonResponse({'applications': [_application_data(application) for application in services.ranked_applicants(request.user, pk)]})


@api_endpoint(['GET'])
def api_applications(request, data):
    services.require_role(request.user)
    query = Application.objects.select_related('candidate', 'job__employer', 'booking__slot')
    query = query.filter(candidate=request.user) if request.user.role == User.Role.CANDIDATE else query.filter(job__employer=request.user)
    return JsonResponse({'applications': [_application_data(application) for application in query.order_by('id')]})


@api_endpoint(['GET', 'POST'], write_role=User.Role.EMPLOYER, target=services.visible_application)
def api_application(request, data, pk):
    application = services.visible_application(request.user, pk) if request.method == 'GET' else services.set_application_status(request.user, pk, data.get('status'))
    return JsonResponse({'application': _application_data(application)})


@api_endpoint(['GET', 'POST'], write_role=User.Role.EMPLOYER)
def api_slots(request, data):
    services.require_role(request.user)
    if request.method == 'POST':
        return JsonResponse({'slot': _slot_data(services.create_slot(request.user, data))}, status=201)
    if request.user.role == User.Role.EMPLOYER:
        slots = request.user.slots.all()
    else:
        application_id = services.object_id(request.GET.get('application_id'), 'application_id')
        application = services.visible_application(request.user, application_id)
        slots = services.available_slots(application)
    return JsonResponse({'slots': [_slot_data(slot) for slot in slots]})


@api_endpoint(['DELETE'], target=services.owned_slot)
def api_slot(request, data, pk):
    services.delete_slot(request.user, pk)
    return JsonResponse({'ok': True})


@api_endpoint(['POST'], role=User.Role.CANDIDATE, target=services.visible_application)
def api_book(request, data, pk):
    booking = services.book_slot(request.user, pk, data.get('slot_id'))
    return JsonResponse({'booking': _booking_data(booking)}, status=201)


def health(request):
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute('SELECT 1')
        cursor.fetchone()
    return JsonResponse({'status': 'ok', 'database': connection.vendor})
