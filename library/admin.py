from django.contrib import admin
from .models import Book, UserBook

# Register your models here.
class UserAdmin(admin.ModelAdmin):
    list_display = ['title', 'author', 'grade', 'subject', 'book_cover', 'pdf_file', 'drive_file_id']
    # left over from the old site and not used now; they were required, so books could not be saved
    exclude = ['allowed_users', 'drive_file_id']

#class UserBook(admin.ModelAdmin):
    #list_display = ['user', 'profile', 'book', 'current', 'read', '']


admin.site.register(Book, UserAdmin)
admin.site.register(UserBook)


