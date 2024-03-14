from django import forms
from django.core.exceptions import ValidationError
from django.forms.models import ModelForm, ModelMultipleChoiceField

from .utils import upsert_geoname
from .widgets import GeonamesAutocompleteSelectMultiple, PosterReleaseCheckboxInput, IsWebProjectCheckboxInput, FileInputWithText, PosterExpoEntranceCheckboxInput, PosterPrintedCheckboxInput
from .models import Poster, GeoNameId, Course, Degree, School, Department, Topic, SubTopic, Method, StudentInfo
from constance import config
from datetime import date
import os


class AddGeonameField(ModelMultipleChoiceField):
    def clean(self, value):
        """
        custom validator that creates geonames id object.
        TODO: add display value, etc. add a custom form field (hidden)?
        :param value:
        :return:
        """

        def add_gn(gn_id):
            if len(gn_id) == 0:
                return None, False
            return upsert_geoname(gn_id)

        # print('field clean: {}'.format(value))
        value = self.prepare_value(value)
        if self.required and not value:
            raise ValidationError(self.error_messages['required'], code='required')
        elif not self.required and not value:
            return self.queryset.none()
        if not isinstance(value, (list, tuple)):
            raise ValidationError(self.error_messages['list'], code='list')

        for gn_id in value:
            add_gn(gn_id)

        qs = self._check_values(value)
        # Since this overrides the inherited ModelChoiceField.clean
        # we run custom validators here
        self.run_validators(value)
        # print('validators run')
        return qs


def get_acad_years():
    choices = []
    start_yr = config.EARLIEST_VALID_YEAR
    today = date.today()
    end_year = today.year
    if today.month > 8:
        end_year += 1
    for i in range(start_yr, end_year):
        val = '{0}-{1}'.format(i, i + 1)
        choices.append((val, val))
    choices.reverse()
    return choices


def get_rankings():
    choices = []
    for i in range(1, 6):
        choices.append((i, str(i)))
    return choices


class PosterForm(ModelForm):
    class Meta:
        model = Poster
        exclude = []
        widgets = {'geoname_ids': GeonamesAutocompleteSelectMultiple, 'methods': forms.CheckboxSelectMultiple,
                   'topics': forms.CheckboxSelectMultiple, 'release_form': PosterReleaseCheckboxInput,
                   'enter_expo': PosterExpoEntranceCheckboxInput, 'printed': PosterPrintedCheckboxInput,
                   'is_web_project': IsWebProjectCheckboxInput, 'pdf_poster': FileInputWithText}
        field_classes = {'geoname_ids': AddGeonameField}

    def __init__(self, *args, **kwargs):
        super(PosterForm, self).__init__(*args, **kwargs)
        self.fields['acad_year'] = forms.ChoiceField(choices=get_acad_years(), label="Academic Year")

        # this field doesn't appear to non-admins
        if 'ranking' in self.fields:
            self.fields['ranking'] = forms.ChoiceField(choices=get_rankings())
            self.fields['ranking'].initial = 3

        self.fields['is_web_project'].label = 'Is your project web-based?'
        self.fields['is_web_project'].help_text = '(e.g. a StoryMap or dashboard)'
        self.fields['geoname_ids'].help_text = 'Where is your project located in the world? Be as specific as possible.'
        self.fields['geoname_ids'].label = 'Area of Study'
        if self.instance:  # Editing an existing instance
            self.fields['course'].queryset = Course.objects.filter(active=True)
            self.fields['topics'].queryset = Topic.objects.filter(active=True)
            self.fields['subtopics'].queryset = SubTopic.objects.filter(active=True)
            self.fields['methods'].queryset = Method.objects.filter(active=True)

    def clean(self):
        cleaned_data = super(PosterForm, self).clean()
        # custom validation for poster field. make sure we have a pdf if it's a poster, image format if web project
        try:
            is_web_project = cleaned_data.get('is_web_project')
            image_name = cleaned_data.get('pdf_poster').name
            image_ext = os.path.splitext(image_name.lower())[1] if len(os.path.splitext(image_name)) == 2 else ''
            if not is_web_project and image_ext != '.pdf':
                raise ValidationError('Poster must be a PDF file with the extension .pdf')
            if is_web_project and image_ext not in ['.png', '.jpg', '.jpeg', '.tif', '.gif']:
                raise ValidationError('Project preview must be an image file with extension .png, .jpg, or .gif')
        except Exception as e:
            raise ValidationError('There is an issue with the selected image. Make sure that it has a valid file '
                                  'extension.')


class StudentInfoForm(ModelForm):
    class Meta:
        model = StudentInfo
        exclude = []
        widgets = {'degree': forms.CheckboxSelectMultiple,
                   'school': forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super(StudentInfoForm, self).__init__(*args, **kwargs)
        self.fields['department'].help_text = 'Select "Not-applicable" if Department is not relevant to you.'
        if self.instance:  # Editing an existing instance
            self.fields['degree'].queryset = Degree.objects.filter(active=True)
            self.fields['school'].queryset = School.objects.filter(active=True)
            self.fields['department'].queryset = Department.objects.filter(active=True)
