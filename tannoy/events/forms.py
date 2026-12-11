from django import forms

from .models import UserProfile


class UserSettingsForm(forms.ModelForm):
    discourse_token = forms.CharField(
        required=False,
        label='Discourse token',
        help_text='Leave blank to keep the current token.',
        widget=forms.PasswordInput(attrs={'class': 'p-form__control'}, render_value=False),
    )

    class Meta:
        model = UserProfile
        fields = ['theme', 'discourse_username', 'discourse_token']
        widgets = {
            'theme': forms.Select(attrs={'class': 'p-form__control'}),
            'discourse_username': forms.TextInput(attrs={'class': 'p-form__control'}),
        }
        labels = {
            'theme': 'Theme',
            'discourse_username': 'Discourse username',
        }

    def clean_discourse_token(self):
        token = self.cleaned_data.get('discourse_token')
        return token or self.instance.discourse_token
