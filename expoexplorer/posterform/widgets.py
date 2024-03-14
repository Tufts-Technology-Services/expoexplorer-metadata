from django import forms
from django.urls import reverse
import logging

import json


logger = logging.getLogger(__name__)


class GeonamesAutocompleteMixin:
    """
    Select widget mixin that loads options from AutocompleteJsonView via AJAX.
    Renders the necessary data attributes for select2 and adds the static form
    media.
    """
    url_name = 'geonames_name_query'

    def __init__(self, attrs=None, choices=(), using=None):
        self.db = using
        self.choices = choices
        self.attrs = {} if attrs is None else attrs.copy()

    def get_url(self):
        return reverse(self.url_name)

    def build_attrs(self, base_attrs, extra_attrs=None):
        """
        Set select2's AJAX attributes.
        Attributes can be set using the html5 data attribute.
        Nested attributes require a double dash as per
        https://select2.org/configuration/data-attributes#nested-subkey-options
        """
        attrs = super().build_attrs(base_attrs, extra_attrs=extra_attrs)
        attrs.setdefault('class', '')
        attrs.update({
            'data-ajax--cache': 'true',
            'data-ajax--type': 'GET',
            'data-ajax--url': self.get_url(),
            'data-theme': 'admin-autocomplete',
            'data-allow-clear': json.dumps(not self.is_required),
            'class': attrs['class'] + (' ' if attrs['class'] else '') + 'geonames-autocomplete',
            'data-placeholder': 'Search GeoNames...',
            'data-width': 'resolve',
            'style': 'width: 50%'
        })
        return attrs

    @property
    def media(self):
        return forms.Media(
            js=(
                'grappelli/jquery/jquery.min.js',
                'admin/js/vendor/select2/select2.full.js',
                'posterform/js/geonames-autocomplete.js',
                'posterform/js/prevent-doublesubmit.js',
            ),
            css={
                'screen': (
                    'admin/css/vendor/select2/select2.css',
                    'admin/css/autocomplete.css',
                    'posterform/css/geonames-autocomplete.css',
                    'posterform/css/prevent-doublesubmit.css',
                ),
            },
        )


class GeonamesAutocompleteSelectMultiple(GeonamesAutocompleteMixin, forms.SelectMultiple):
    pass


class PosterReleaseCheckboxInput(forms.CheckboxInput):
    template_name = 'posterform/poster_release_checkbox.html'


class PosterExpoEntranceCheckboxInput(forms.CheckboxInput):
    template_name = 'posterform/expo_entrance_checkbox.html'


class PosterPrintedCheckboxInput(forms.CheckboxInput):
    template_name = 'posterform/poster_printed_checkbox.html'


class IsWebProjectCheckboxInput(forms.CheckboxInput):
    template_name = 'posterform/is_web_project_checkbox.html'


class FileInputWithText(forms.FileInput):
    template_name = 'posterform/project_preview_upload.html'
