from django.contrib import admin
from django.contrib.admin.forms import AdminAuthenticationForm
from django.core.exceptions import ValidationError

from userauths import signin
from userauths.models import Profile, School, User


class AdminSignInForm(AdminAuthenticationForm):
    """The admin shares the website's limit on wrong passwords."""

    def clean(self):
        email, password = self.cleaned_data.get('username'), self.cleaned_data.get('password')
        if email and password:
            self.user_cache, problem = signin.check(email, password, self.request)
            if problem:
                raise ValidationError(problem[1], code=problem[0])
            self.confirm_login_allowed(self.user_cache)
        return self.cleaned_data


admin.site.login_form = AdminSignInForm


# Register your models here.
class UserAdmin(admin.ModelAdmin):
    list_display = ['username', 'email', 'terms_version', 'terms_accepted_at']
    readonly_fields = ['terms_version', 'terms_accepted_at']

class ProfileAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'profile_picture']

admin.site.register(User, UserAdmin)
admin.site.register(Profile, ProfileAdmin)


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    """Schools learners pick. Ones they ask for arrive unapproved: approve them to show them on boards."""
    list_display = ['name', 'county', 'approved', 'learners']
    list_filter = ['approved', 'county']
    list_editable = ['approved']
    search_fields = ['name']

    @admin.display(description='Learners')
    def learners(self, obj):
        return obj.profiles.count()
