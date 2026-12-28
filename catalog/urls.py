from django.urls import path

from . import views

app_name = 'catalog'

urlpatterns = [
    # Server-side DataTables feed for the admin product manager (Phase 2).
    path('admin-tools/products/data/', views.products_datatable, name='products_datatable'),
    path('admin-tools/products/', views.products_manager, name='products_manager'),
]
