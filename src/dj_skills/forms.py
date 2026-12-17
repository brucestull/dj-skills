from django import forms

from .models import CheckIn, Skill


class CheckInForm(forms.ModelForm):
    class Meta:
        model = CheckIn
        fields = ["emotion", "strength", "distortion", "note"]
        error_messages = {"emotion": {"required": "Choose an emotion to save your check-in."}}


class SkillForm(forms.ModelForm):
    class Meta:
        model = Skill
        fields = ["name", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}
