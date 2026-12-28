from django.urls import path

from . import views

app_name = 'storefront'

urlpatterns = [
    path('', views.home, name='home'),
    path('terms/', views.terms, name='terms'),
    path('privacy/', views.privacy, name='privacy'),
    path('track/', views.track_order, name='track_order'),
    path('shop/', views.product_list, name='product_list'),
    path('search/', views.live_search, name='live_search'),
    path('p/<slug:slug>/', views.product_detail, name='product_detail'),
    path('p/<slug:slug>/review/', views.add_review, name='add_review'),
]
