from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import Job, User


class RegisterForm(forms.Form):
    username = forms.CharField(max_length=150)
    email = forms.EmailField(required=False)
    display_name = forms.CharField(max_length=100)
    role = forms.ChoiceField(choices=User.Role.choices)
    password = forms.CharField(min_length=8, max_length=4096, strip=False, widget=forms.PasswordInput)


class CandidateForm(forms.Form):
    display_name = forms.CharField(max_length=100)
    skills_text = forms.CharField(required=False, max_length=10000, label='Technical skills', help_text='Separate skills with commas. Matching ignores case and extra spaces.')
    resume = forms.CharField(required=False, max_length=50000, strip=False, widget=forms.Textarea(attrs={'rows': 10}), help_text='Private: only you can view this text.')


class CompanyForm(forms.Form):
    company_name = forms.CharField(max_length=150)
    company_description = forms.CharField(max_length=50000, widget=forms.Textarea(attrs={'rows': 6}))


class JobForm(forms.Form):
    title = forms.CharField(max_length=180)
    description = forms.CharField(max_length=50000, widget=forms.Textarea(attrs={'rows': 8}))
    skills_text = forms.CharField(required=False, max_length=10000, label='Required skills', help_text='Comma-separated. Leave empty for a 100% baseline score for every candidate.')


class SlotForm(forms.Form):
    job = forms.ModelChoiceField(queryset=Job.objects.none(), label='Related job')
    start = forms.DateTimeField(widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'), help_text='Asia/Shanghai (UTC+08:00)')
    end = forms.DateTimeField(widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'), help_text='Exactly 30 minutes after the start.')

    def __init__(self, *args, employer, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['job'].queryset = Job.objects.filter(employer=employer).order_by('title', 'id')


LoginForm = AuthenticationForm
