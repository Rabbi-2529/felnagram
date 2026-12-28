from django.urls import path

from . import views

app_name = 'orders'

urlpatterns = [
    path('cart/', views.cart_detail, name='cart'),
    path('cart/add/', views.cart_add, name='cart_add'),
    path('cart/update/', views.cart_update, name='cart_update'),
    path('cart/remove/', views.cart_remove, name='cart_remove'),
    path('cart/coupon/apply/', views.coupon_apply, name='coupon_apply'),
    path('cart/coupon/remove/', views.coupon_remove, name='coupon_remove'),
    path('checkout/', views.checkout, name='checkout'),
    path('pay/sandbox/<str:txn>/', views.pay_sandbox, name='pay_sandbox'),
    path('pay/callback/<str:txn>/', views.payment_callback, name='payment_callback'),
    path('order/<str:order_number>/', views.order_complete, name='complete'),
    path('order/<str:order_number>/invoice/', views.invoice, name='invoice'),
]
