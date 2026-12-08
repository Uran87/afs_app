from django.contrib import admin

from .models import MaterialBatch, MaterialFile, MaterialUpload


@admin.register(MaterialBatch)
class MaterialBatchAdmin(admin.ModelAdmin):
    list_display = ("application", "status", "created_by", "created_at")
    list_filter = ("status",)


@admin.register(MaterialFile)
class MaterialFileAdmin(admin.ModelAdmin):
    list_display = ("original_name", "batch", "status", "size_bytes", "created_at")
    list_filter = ("status", "content_type")
    search_fields = ("original_name", "storage_key")


@admin.register(MaterialUpload)
class MaterialUploadAdmin(admin.ModelAdmin):
    list_display = ("filename", "batch", "status", "size_bytes", "created_at")
    list_filter = ("status",)
