import json
import re

from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import Job, User
from .services import _OFFSET_SUFFIX


class BrowserTextField(forms.CharField):
    def widget_attrs(self, widget):
        attrs = super().widget_attrs(widget)
        # Native maxlength counts UTF-16 units, while the server counts code points.
        attrs.pop('maxlength', None)
        return attrs

    def to_python(self, value):
        if isinstance(self.widget, forms.Textarea) and isinstance(value, str):
            value = value.replace('\r\n', '\n').replace('\r', '\n')
        return super().to_python(value)


class BrowserEmailField(forms.EmailField):
    def widget_attrs(self, widget):
        attrs = super().widget_attrs(widget)
        # Native maxlength counts UTF-16 units; the server checks the normalized length in code.
        attrs.pop('maxlength', None)
        return attrs


class SkillListField(forms.CharField):
    """Keep simple comma-separated entry, using JSON when a skill contains a separator."""

    def prepare_value(self, value):
        if not isinstance(value, list):
            return super().prepare_value(value)
        if any(',' in skill or '\n' in skill or '\r' in skill or skill.startswith('[') for skill in value):
            return json.dumps(value, ensure_ascii=False)
        return ', '.join(value)

    def to_python(self, value):
        text = super().to_python(value)
        if text.startswith('[') and text[1:].lstrip().startswith(('"', ']')):
            try:
                items = json.loads(text)
            except (ValueError, RecursionError) as error:
                raise forms.ValidationError('Enter a valid JSON list of skills.') from error
            if not isinstance(items, list) or not all(isinstance(item, str) for item in items):
                raise forms.ValidationError('Enter a JSON list of text skills.')
            return items
        return [item.strip() for item in text.split(',')] if text else []


class RegisterForm(forms.Form):
    username = BrowserTextField(max_length=150)
    email = BrowserEmailField(required=False)
    display_name = BrowserTextField(max_length=100)
    role = forms.ChoiceField(choices=User.Role.choices)
    password = BrowserTextField(min_length=8, max_length=4096, strip=False, widget=forms.PasswordInput)


class CandidateForm(forms.Form):
    display_name = BrowserTextField(max_length=100)
    skills_text = SkillListField(required=False, label='Technical skills', help_text='Separate skills with commas, or enter a JSON array to include a comma inside a skill.')
    resume = BrowserTextField(required=False, max_length=50000, strip=False, widget=forms.Textarea(attrs={'rows': 10}), help_text='Private: only you can view this text.')

    def clean_resume(self):
        value = self.cleaned_data['resume']
        initial = self.initial.get('resume', '')
        # Browsers normalize textarea line endings. Preserve the stored raw text
        # when the owner submits the field without editing its visible contents.
        return initial if value == self.fields['resume'].to_python(initial) else value


class CompanyForm(forms.Form):
    company_name = BrowserTextField(max_length=150)
    company_description = BrowserTextField(max_length=50000, widget=forms.Textarea(attrs={'rows': 6}))


class JobForm(forms.Form):
    title = BrowserTextField(max_length=180)
    description = BrowserTextField(max_length=50000, widget=forms.Textarea(attrs={'rows': 8}))
    skills_text = SkillListField(required=False, label='Required skills', help_text='Separate skills with commas, or enter a JSON array to include a comma inside a skill. Leave empty for a 100% baseline score.')


class OffsetCheckedDateTimeField(forms.DateTimeField):
    """datetime-local sends no offset; a typed offset gets the same check as the API."""

    def to_python(self, value):
        if isinstance(value, str):
            text = value.strip()
            parts = re.split(r'[Tt ]', text, maxsplit=1)
            if len(parts) == 2 and re.search(r'[+\-Zz]', parts[1]) and not _OFFSET_SUFFIX.search(text):
                raise forms.ValidationError('Use a date and time with a valid whole-second timezone offset.')
        return super().to_python(value)


class SlotForm(forms.Form):
    job = forms.ModelChoiceField(queryset=Job.objects.none(), label='Related job')
    start = OffsetCheckedDateTimeField(widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'), help_text='Asia/Shanghai (UTC+08:00)')
    end = OffsetCheckedDateTimeField(widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'), help_text='Exactly 30 minutes after the start.')

    def __init__(self, *args, employer, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['job'].queryset = Job.objects.filter(employer=employer).order_by('title', 'id')


class LoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Native maxlength counts UTF-16 units, while usernames are limited in code points.
        self.fields['username'].widget.attrs.pop('maxlength', None)
