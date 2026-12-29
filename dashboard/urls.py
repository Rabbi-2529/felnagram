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

    # A2 — Products
    path('products/', views.products_list, name='products'),
    path('products/data/', views.products_data, name='products_data'),
    path('products/new/', views.product_create, name='product_create'),
    path('products/<int:pk>/', views.product_edit, name='product_edit'),
    path('products/<int:pk>/delete/', views.product_delete, name='product_delete'),

    # A5 — Coupons
    path('coupons/', views.coupons_list, name='coupons'),
    path('coupons/new/', views.coupon_create, name='coupon_create'),
    path('coupons/<int:pk>/', views.coupon_edit, name='coupon_edit'),
    path('coupons/<int:pk>/delete/', views.coupon_delete, name='coupon_delete'),

    # A6 — Reviews
    path('reviews/', views.reviews_list, name='reviews'),
    path('reviews/<int:pk>/action/', views.review_action, name='review_action'),

    # A6 — Customers
    path('customers/', views.customers_list, name='customers'),
    path('customers/<int:pk>/', views.customer_detail, name='customer_detail'),

    # A7 — Settings
    path('settings/', views.settings_page, name='settings'),

    # A8 — Reports
    path('reports/', views.reports_page, name='reports'),
    path('reports/export/', views.reports_export, name='reports_export'),
]
