from django.contrib import admin
from userauths.models import Profile, School, User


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
