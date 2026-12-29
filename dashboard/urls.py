from django.urls import path

from . import views

app_name = 'dashboard'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('', views.home, name='home'),

    # A3 — Orders
    path('orders/', views.orders_list, name='orders'),
    path('orders/data/', views.orders_data, name='orders_data'),
    path('orders/<str:order_number>/', views.order_detail, name='order_detail'),
    path('orders/<str:order_number>/courier/', views.order_send_courier, name='order_send_courier'),
    path('orders/<str:order_number>/courier/refresh/', views.shipment_refresh, name='shipment_refresh'),

    # A4 — Couriers
    path('couriers/', views.couriers_page, name='couriers'),
]
